from datetime import date, datetime, timedelta
from functools import wraps

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook

from accounts.decorators import tenant_required
from accounts.permissions import can_edit, has_perm
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from mosques.models import MasjidUnit

from .forms import BudgetForm, FundCategoryForm, TransactionForm, UnitForm
from .models import Budget, FundCategory, Transaction

SCOPE_LABELS = {"masjid": "Keuangan Masjid", "wakaf": "Keuangan Wakaf"}
SCOPE_PERMS = {"masjid": "finance", "wakaf": "finance_wakaf"}


def nav_keuangan_masjid(user, masjid):
    return has_perm(user, "finance.transactions", masjid) or has_perm(user, "finance.reports", masjid)


def nav_keuangan_wakaf(user, masjid):
    return has_perm(user, "finance_wakaf.transactions", masjid) or has_perm(user, "finance_wakaf.reports", masjid)


def _scope(request):
    """Lingkungan keuangan berdasarkan namespace URL: finance -> masjid, finance_wakaf -> wakaf."""
    ns = getattr(getattr(request, "resolver_match", None), "namespace", "") or ""
    return "wakaf" if ns.startswith("finance_wakaf") else "masjid"


def _perms(scope):
    return SCOPE_PERMS.get(scope, "finance")


def scoped_perm(name, require_full=False):
    """Decorator izin yang memilih permission sesuai scope (finance.* / finance_wakaf.*)."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            masjid = getattr(request, "masjid", None)
            perm = f"{_perms(_scope(request))}.{name}"
            if not has_perm(request.user, perm, masjid):
                raise PermissionDenied("Anda tidak memiliki akses ke fitur ini.")
            if require_full and not can_edit(request.user, perm, masjid):
                raise PermissionDenied("Peran Anda hanya dapat melihat data ini.")
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


def _ctx(request, **extra):
    scope = _scope(request)
    ns = "finance_wakaf" if scope == "wakaf" else "finance"
    urls = {name: f"{ns}:{name}" for name in (
        "dashboard", "transaksi_list", "transaksi_tambah", "transaksi_edit", "transaksi_void",
        "laporan", "laporan_print", "laporan_export", "anggaran_list",
        "anggaran_tambah", "anggaran_edit", "pengaturan", "kategori_list", "kategori_tambah",
        "unit_list", "unit_tambah", "dana_summary",
    )}
    ps = _perms(scope)
    user = request.user
    scope_perms = {
        "categories_view": has_perm(user, f"{ps}.categories", request.masjid),
        "categories_edit": can_edit(user, f"{ps}.categories", request.masjid),
        "unit_view": has_perm(user, f"{ps}.unit", request.masjid),
        "unit_edit": can_edit(user, f"{ps}.unit", request.masjid),
        "reports_view": has_perm(user, f"{ps}.reports", request.masjid),
        "transactions_view": has_perm(user, f"{ps}.transactions", request.masjid),
    }
    ctx = {
        "masjid": request.masjid,
        "scope": scope,
        "scope_key": scope,
        "scope_label": SCOPE_LABELS[scope],
        "scope_title": "Wakaf" if scope == "wakaf" else "Masjid",
        "urls": urls,
        "scope_perms": scope_perms,
        "other_url": "finance:dashboard" if scope == "wakaf" else "finance_wakaf:dashboard",
    }
    ctx.update(extra)
    return ctx


def _tanggal_parse(val):
    try:
        return datetime.strptime(val, "%Y-%m-%d").date() if val else None
    except ValueError:
        return None


def _bulan_parse(val):
    """Terima '2026-12' (month input) atau '2026-12-01', kembalikan tanggal 1 bulan itu."""
    if val:
        try:
            if len(val) == 7:
                return datetime.strptime(val, "%Y-%m").date().replace(day=1)
            return datetime.strptime(val, "%Y-%m-%d").date().replace(day=1)
        except ValueError:
            pass
    return date.today().replace(day=1)


def _add_months(d, months):
    y, m = divmod(d.year * 12 + (d.month - 1) + months, 12)
    return date(y, m + 1, 1)


def _pct(part, whole):
    try:
        return round(float(part) / float(whole) * 100)
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


DONUT_COLORS = ["#042f24", "#0b5a45", "#2f8f6b", "#C5A059", "#E5CE8C", "#C7D8CB", "#94a3b8", "#b08a1e"]


def _short_rupiah(n):
    """12.300.000 -> '12 jt' ; 1.200.000.000 -> '1,2 M' ; 800.000 -> '800 rb'."""
    n = float(n)
    if n >= 1_000_000_000:
        v = f"{n / 1_000_000_000:.1f}".rstrip("0").rstrip(".").replace(".", ",")
        return v + " M"
    if n >= 1_000_000:
        return f"{round(n / 1_000_000)} jt"
    if n >= 1_000:
        return f"{round(n / 1_000)} rb"
    return str(int(n))


def _tx_qs(masjid, scope):
    return Transaction.objects.filter(masjid=masjid, scope=scope)


def _make_data(masjid, scope, today):
    """Reusable data-fetching for both dashboard and index."""
    first_day = today.replace(day=1)
    last_day = (_add_months(first_day, 1) - timedelta(days=1))
    prev_first = _add_months(first_day, -1)
    prev_last = first_day - timedelta(days=1)

    qs = Transaction.objects.filter(masjid=masjid, scope=scope, is_void=False).order_by("-tanggal", "-id")
    total_masuk = qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    total_keluar = qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    bulan_qs = qs.filter(tanggal__gte=first_day, tanggal__lte=last_day)
    bulan_masuk = bulan_qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    bulan_keluar = bulan_qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    prev_qs = qs.filter(tanggal__gte=prev_first, tanggal__lte=prev_last)
    prev_masuk = prev_qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    prev_keluar = prev_qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0

    def _delta(now_val, prev_val):
        if not prev_val:
            return None
        return round((float(now_val) - float(prev_val)) / float(prev_val) * 100, 1)

    delta_masuk = _delta(bulan_masuk, prev_masuk)
    delta_keluar = _delta(bulan_keluar, prev_keluar)

    labels, masuk_bulan, keluar_bulan, months_iso = [], [], [], []
    agg = {}
    for row in qs.filter(tanggal__gte=_add_months(first_day, -11)).values(
        "tanggal__year", "tanggal__month", "jenis"
    ).annotate(s=Sum("nominal")):
        agg[(row["tanggal__year"], row["tanggal__month"], row["jenis"])] = row["s"] or 0
    for i in range(11, -1, -1):
        d = _add_months(first_day, -i)
        months_iso.append(d.isoformat())
        labels.append(d.strftime("%b"))
        masuk_bulan.append(float(agg.get((d.year, d.month, "masuk"), 0)))
        keluar_bulan.append(float(agg.get((d.year, d.month, "keluar"), 0)))
    max_value = max(masuk_bulan + keluar_bulan + [1]) or 1
    chart_axis = [_short_rupiah(max_value * f) for f in (1, 2 / 3, 1 / 3)] + ["0"]
    chart = []
    for i, label in enumerate(labels):
        chart.append({
            "label": label, "iso": months_iso[i],
            "masuk": f"{masuk_bulan[i] / max_value * 100:.1f}",
            "keluar": f"{keluar_bulan[i] / max_value * 100:.1f}",
            "masuk_val": masuk_bulan[i], "keluar_val": keluar_bulan[i],
        })
    total_masuk_12 = sum(masuk_bulan)
    total_keluar_12 = sum(keluar_bulan)
    surplus_12 = total_masuk_12 - total_keluar_12

    komposisi = []
    per_kategori = list(bulan_qs.filter(jenis="masuk").values("kategori__nama").annotate(s=Sum("nominal")).order_by("-s"))
    total_komposisi = sum((row["s"] or 0) for row in per_kategori) or 0
    for idx, row in enumerate(per_kategori[:8]):
        pct = _pct(row["s"] or 0, total_komposisi)
        komposisi.append({"nama": row["kategori__nama"], "nominal": row["s"] or 0, "pct": pct, "color": DONUT_COLORS[idx % len(DONUT_COLORS)]})
    stops = []
    acc = 0
    for k in komposisi:
        seg = k["pct"] if k["pct"] else 0
        stops.append(f"{k['color']} {acc}% {acc + seg}%")
        acc += seg
    if acc < 100:
        stops.append(f"#eef3ef {acc}% 100%")
    donut_gradient = ", ".join(stops) or "#eef3ef 0% 100%"

    transactions = qs.filter(is_void=False)[:4]

    return {
        "total_masuk": total_masuk, "total_keluar": total_keluar, "saldo": total_masuk - total_keluar,
        "bulan_masuk": bulan_masuk, "bulan_keluar": bulan_keluar, "bulan_saldo": bulan_masuk - bulan_keluar,
        "delta_masuk": delta_masuk, "chart": chart, "chart_axis": chart_axis,
        "total_masuk_12": total_masuk_12, "total_keluar_12": total_keluar_12, "surplus_12": surplus_12,
        "komposisi": komposisi, "total_komposisi": total_komposisi, "donut_gradient": donut_gradient,
        "transactions": transactions, "bulan_label": first_day,
    }


@tenant_required
def index(request):
    """Halaman utama keuangan: ringkasan gabungan Masjid + Wakaf."""
    masjid = request.masjid
    today = timezone.localdate()

    has_masjid = nav_keuangan_masjid(request.user, masjid)
    has_wakaf = nav_keuangan_wakaf(request.user, masjid)
    if not has_masjid and not has_wakaf:
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied("Anda tidak memiliki akses ke keuangan masjid ini.")

    data_masjid = _make_data(masjid, "masjid", today) if has_masjid else None
    data_wakaf = _make_data(masjid, "wakaf", today) if has_wakaf else None

    active_tab = request.GET.get("tab", "")
    if active_tab not in ("masjid", "wakaf"):
        active_tab = "masjid" if has_masjid else ("wakaf" if has_wakaf else "")
    if active_tab == "masjid" and not has_masjid:
        active_tab = "wakaf" if has_wakaf else ""
    if active_tab == "wakaf" and not has_wakaf:
        active_tab = "masjid" if has_masjid else ""

    context = {
        "masjid": masjid,
        "data_masjid": data_masjid,
        "data_wakaf": data_wakaf,
        "active_tab": active_tab,
        "has_masjid": has_masjid,
        "has_wakaf": has_wakaf,
        "urls": {
            "masjid_dashboard": "finance:dashboard",
            "masjid_transaksi_list": "finance:transaksi_list",
            "masjid_transaksi_tambah": "finance:transaksi_tambah",
            "masjid_laporan": "finance:laporan",
            "masjid_anggaran_list": "finance:anggaran_list",
            "masjid_pengaturan": "finance:pengaturan",
            "wakaf_dashboard": "finance_wakaf:dashboard",
            "wakaf_transaksi_list": "finance_wakaf:transaksi_list",
            "wakaf_transaksi_tambah": "finance_wakaf:transaksi_tambah",
            "wakaf_laporan": "finance_wakaf:laporan",
            "wakaf_anggaran_list": "finance_wakaf:anggaran_list",
            "wakaf_pengaturan": "finance_wakaf:pengaturan",
        },
    }
    return render(request, "finance/index.html", context)


@tenant_required
@scoped_perm("transactions")
def dashboard(request):
    scope = _scope(request)
    masjid = request.masjid
    today = timezone.localdate()
    first_day = today.replace(day=1)
    last_day = (_add_months(first_day, 1) - timedelta(days=1))
    prev_first = _add_months(first_day, -1)
    prev_last = first_day - timedelta(days=1)

    transactions = _tx_qs(masjid, scope).filter(is_void=False).order_by("-tanggal", "-id")
    total_masuk = transactions.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    total_keluar = transactions.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    bulan_qs = transactions.filter(tanggal__gte=first_day, tanggal__lte=last_day)
    bulan_masuk = bulan_qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    bulan_keluar = bulan_qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    prev_qs = transactions.filter(tanggal__gte=prev_first, tanggal__lte=prev_last)
    prev_masuk = prev_qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    prev_keluar = prev_qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0

    def _delta(now_val, prev_val):
        if not prev_val:
            return None
        return round((float(now_val) - float(prev_val)) / float(prev_val) * 100, 1)

    delta_masuk = _delta(bulan_masuk, prev_masuk)
    delta_keluar = _delta(bulan_keluar, prev_keluar)

    labels, masuk_bulan, keluar_bulan, months_iso = [], [], [], []
    agg = {}
    for row in transactions.filter(tanggal__gte=_add_months(first_day, -11)).values(
        "tanggal__year", "tanggal__month", "jenis"
    ).annotate(s=Sum("nominal")):
        agg[(row["tanggal__year"], row["tanggal__month"], row["jenis"])] = row["s"] or 0
    for i in range(11, -1, -1):
        d = _add_months(first_day, -i)
        months_iso.append(d.isoformat())
        labels.append(d.strftime("%b"))
        masuk_bulan.append(float(agg.get((d.year, d.month, "masuk"), 0)))
        keluar_bulan.append(float(agg.get((d.year, d.month, "keluar"), 0)))
    max_value = max(masuk_bulan + keluar_bulan + [1]) or 1
    chart_axis = [_short_rupiah(max_value * f) for f in (1, 2 / 3, 1 / 3)] + ["0"]
    chart = []
    for i, label in enumerate(labels):
        chart.append({
            "label": label,
            "iso": months_iso[i],
            "masuk": f"{masuk_bulan[i] / max_value * 100:.1f}",
            "keluar": f"{keluar_bulan[i] / max_value * 100:.1f}",
            "masuk_val": masuk_bulan[i],
            "keluar_val": keluar_bulan[i],
        })
    total_masuk_12 = sum(masuk_bulan)
    total_keluar_12 = sum(keluar_bulan)
    surplus_12 = total_masuk_12 - total_keluar_12

    realisasi = {}
    for row in bulan_qs.values("kategori_id", "jenis").annotate(s=Sum("nominal")):
        realisasi[(row["kategori_id"], row["jenis"])] = row["s"] or 0
    anggaran_rows = []
    for b in Budget.objects.filter(masjid=masjid, scope=scope, periode=first_day).select_related("kategori").order_by("kategori__nama"):
        terpakai = realisasi.get((b.kategori_id, b.jenis), 0)
        pct = _pct(terpakai, b.nominal)
        anggaran_rows.append({
            "nama": b.kategori.nama,
            "jenis": b.get_jenis_display(),
            "jenis_key": b.jenis,
            "batas": b.nominal,
            "terpakai": terpakai,
            "pct": pct,
            "bar_pct": min(100, pct),
            "sisa": max(0, b.nominal - terpakai),
            "over": pct > 100,
            "warn": 80 <= pct <= 100,
        })

    komposisi = []
    per_kategori = list(
        bulan_qs.filter(jenis="masuk").values("kategori__nama").annotate(s=Sum("nominal")).order_by("-s")
    )
    total_komposisi = sum((row["s"] or 0) for row in per_kategori) or 0
    for idx, row in enumerate(per_kategori[:8]):
        pct = _pct(row["s"] or 0, total_komposisi)
        komposisi.append({
            "nama": row["kategori__nama"],
            "nominal": row["s"] or 0,
            "pct": pct,
            "color": DONUT_COLORS[idx % len(DONUT_COLORS)],
        })
    stops = []
    acc = 0
    for k in komposisi:
        seg = k["pct"] if k["pct"] else 0
        stops.append(f"{k['color']} {acc}% {acc + seg}%")
        acc += seg
    if acc < 100:
        stops.append(f"#eef3ef {acc}% 100%")
    donut_gradient = ", ".join(stops) or "#eef3ef 0% 100%"

    context = _ctx(request,
        transactions=transactions[:6],
        total_masuk=total_masuk,
        total_keluar=total_keluar,
        saldo=total_masuk - total_keluar,
        bulan_masuk=bulan_masuk,
        bulan_keluar=bulan_keluar,
        bulan_saldo=bulan_masuk - bulan_keluar,
        prev_masuk=prev_masuk,
        prev_keluar=prev_keluar,
        delta_masuk=delta_masuk,
        delta_keluar=delta_keluar,
        chart=chart,
        chart_axis=chart_axis,
        total_masuk_12=total_masuk_12,
        total_keluar_12=total_keluar_12,
        surplus_12=surplus_12,
        anggaran_rows=anggaran_rows,
        komposisi=komposisi,
        total_komposisi=total_komposisi,
        donut_gradient=donut_gradient,
        bulan_label=first_day,
        jenis_filter=request.GET.get("jenis", ""),
    )
    if request.GET.get("jenis") in ("masuk", "keluar"):
        context["transactions"] = transactions.filter(jenis=request.GET["jenis"])[:6]
    return render(request, "finance/dashboard.html", context)


@tenant_required
@scoped_perm("transactions")
def transaksi_list(request):
    scope = _scope(request)
    masjid = request.masjid
    qs = _tx_qs(masjid, scope).select_related("kategori", "unit").order_by("-tanggal", "-id")
    q = request.GET.get("q", "").strip()
    jenis = request.GET.get("jenis", "")
    kategori = request.GET.get("kategori", "")
    if q:
        qs = qs.filter(Q(keterangan__icontains=q) | Q(referensi__icontains=q) | Q(kategori__nama__icontains=q))
    if jenis:
        qs = qs.filter(jenis=jenis)
    if kategori:
        qs = qs.filter(kategori_id=kategori)
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    categories = FundCategory.objects.filter(masjid=masjid, scope=scope)
    return render(request, "finance/transaksi_list.html", _ctx(request,
        transactions=page, page_obj=page, categories=categories, q=q, jenis=jenis, kategori=kategori,
    ))


@tenant_required
@scoped_perm("transactions")
def transaksi_tambah(request):
    scope = _scope(request)
    masjid = request.masjid
    if request.method == "POST":
        form = TransactionForm(request.POST, request.FILES, masjid=masjid, scope=scope)
        if form.is_valid():
            t = form.save(commit=False)
            t.masjid = masjid
            t.scope = scope
            t.created_by = request.user
            t.save()
            messages.success(request, "Transaksi berhasil dicatat.")
            return redirect(_ctx(request)["urls"]["transaksi_list"])
    else:
        form = TransactionForm(masjid=masjid, scope=scope)
    return render(request, "finance/transaksi_form.html", _ctx(request, form=form, action="Tambah"))


@tenant_required
@scoped_perm("transactions")
def transaksi_edit(request, pk):
    scope = _scope(request)
    masjid = request.masjid
    t = get_object_or_404(Transaction, pk=pk, masjid=masjid, scope=scope)
    if t.is_void:
        messages.error(request, "Transaksi void tidak dapat diubah.")
        return redirect(_ctx(request)["urls"]["transaksi_list"])
    if request.method == "POST":
        form = TransactionForm(request.POST, request.FILES, instance=t, masjid=masjid, scope=scope)
        if form.is_valid():
            form.save()
            messages.success(request, "Transaksi diperbarui.")
            return redirect(_ctx(request)["urls"]["transaksi_list"])
    else:
        form = TransactionForm(instance=t, masjid=masjid, scope=scope)
    return render(request, "finance/transaksi_form.html", _ctx(request, form=form, action="Ubah", objek=t))


@tenant_required
@scoped_perm("transactions")
def transaksi_void(request, pk):
    scope = _scope(request)
    masjid = request.masjid
    t = get_object_or_404(Transaction, pk=pk, masjid=masjid, scope=scope)
    if request.method == "POST":
        alasan = request.POST.get("alasan", "").strip()
        if not alasan:
            messages.error(request, "Alasan void wajib diisi.")
        else:
            t.is_void = True
            t.void_reason = alasan
            t.voided_by = request.user
            t.voided_at = timezone.now()
            t.save(update_fields=["is_void", "void_reason", "voided_by", "voided_at"])
            messages.success(request, "Transaksi ditandai void.")
            return redirect(_ctx(request)["urls"]["transaksi_list"])
    return render(request, "finance/transaksi_void.html", _ctx(request, objek=t))


@tenant_required
@scoped_perm("categories")
def kategori_list(request):
    scope = _scope(request)
    masjid = request.masjid
    categories = FundCategory.objects.filter(masjid=masjid, scope=scope).order_by("nama")
    return render(request, "finance/kategori_list.html", _ctx(request, categories=categories))


@tenant_required
@scoped_perm("categories")
def kategori_tambah(request):
    scope = _scope(request)
    masjid = request.masjid
    if request.method == "POST":
        form = FundCategoryForm(request.POST, scope=scope)
        if form.is_valid():
            k = form.save(commit=False)
            k.masjid = masjid
            k.scope = scope
            k.save()
            messages.success(request, "Kategori dana ditambahkan.")
            return redirect(_ctx(request)["urls"]["pengaturan"])
    else:
        form = FundCategoryForm(scope=scope)
    return render(request, "finance/kategori_form.html", _ctx(request, form=form))


def _filter_laporan(request, qs):
    dari = _tanggal_parse(request.GET.get("dari"))
    sampai = _tanggal_parse(request.GET.get("sampai"))
    kategori_id = request.GET.get("kategori")
    jenis = request.GET.get("jenis")
    if dari:
        qs = qs.filter(tanggal__gte=dari)
    if sampai:
        qs = qs.filter(tanggal__lte=sampai)
    if jenis:
        qs = qs.filter(jenis=jenis)
    if kategori_id:
        qs = qs.filter(kategori_id=kategori_id)
    return qs, dari, sampai, kategori_id, jenis


@tenant_required
@scoped_perm("reports")
def laporan(request):
    """Laporan Keuangan dengan tab: Transaksi | Per Kategori | Per Unit (Rekap Dana)."""
    scope = _scope(request)
    masjid = request.masjid
    tab = request.GET.get("tab", "transaksi")
    if tab not in ("transaksi", "kategori", "unit"):
        tab = "transaksi"
    qs = _tx_qs(masjid, scope).filter(is_void=False)
    qs, dari, sampai, kategori_id, jenis = _filter_laporan(request, qs)

    total = qs.aggregate(s=Sum("nominal"))["s"] or 0
    masuk = qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    keluar = qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    detail_per_kategori = qs.values("kategori__nama").annotate(total=Sum("nominal")).order_by("-total")

    kategori_rows = []
    for row in qs.values("kategori__nama", "kategori__jenis").annotate(
        masuk=Sum("nominal", filter=Q(jenis="masuk")),
        keluar=Sum("nominal", filter=Q(jenis="keluar")),
    ).order_by("kategori__nama"):
        m_in, m_out = row["masuk"] or 0, row["keluar"] or 0
        kategori_rows.append({
            "nama": row["kategori__nama"],
            "jenis": dict(FundCategory.JENIS_CHOICES).get(row["kategori__jenis"], row["kategori__jenis"]),
            "masuk": m_in, "keluar": m_out, "saldo": m_in - m_out,
        })

    unit_rows = []
    for row in qs.values("unit__nama").annotate(
        masuk=Sum("nominal", filter=Q(jenis="masuk")),
        keluar=Sum("nominal", filter=Q(jenis="keluar")),
    ).order_by("unit__nama"):
        m_in, m_out = row["masuk"] or 0, row["keluar"] or 0
        unit_rows.append({
            "nama": row["unit__nama"] or "Tanpa unit",
            "masuk": m_in, "keluar": m_out, "saldo": m_in - m_out,
        })

    return render(request, "finance/laporan.html", _ctx(request,
        transactions=qs[:200], total=total, masuk=masuk, keluar=keluar,
        detail_per_kategori=detail_per_kategori, dari=dari, sampai=sampai,
        jenis=jenis, kategori_id=kategori_id, tab=tab,
        kategori_rows=kategori_rows, unit_rows=unit_rows,
        saldo=masuk - keluar,
        kategoris=FundCategory.objects.filter(masjid=masjid, scope=scope),
    ))


@tenant_required
@scoped_perm("reports")
def laporan_print(request):
    scope = _scope(request)
    masjid = request.masjid
    qs = _tx_qs(masjid, scope).filter(is_void=False).select_related("kategori", "unit")
    qs, dari, sampai, kategori_id, jenis = _filter_laporan(request, qs)

    masuk = qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    keluar = qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    per_kategori = qs.values("kategori__nama").annotate(total=Sum("nominal")).order_by("-total")

    return render(request, "finance/laporan_print.html", _ctx(request,
        transactions=qs.order_by("tanggal", "id")[:500],
        masuk=masuk, keluar=keluar, saldo=masuk - keluar,
        per_kategori=per_kategori, dari=dari, sampai=sampai,
        jenis=jenis, kategori_id=kategori_id,
        autoprint=request.GET.get("autoprint") == "1",
    ))


@tenant_required
@scoped_perm("reports")
def laporan_export(request, format):
    scope = _scope(request)
    masjid = request.masjid
    qs = _tx_qs(masjid, scope).filter(is_void=False)
    qs, dari, sampai, kategori_id, jenis = _filter_laporan(request, qs)

    if format == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Laporan " + SCOPE_LABELS[scope]
        ws.append(["Tanggal", "Jenis", "Kategori", "Nominal", "Metode", "Keterangan", "Referensi", "Dibuat oleh"])
        for t in qs:
            ws.append([t.tanggal.strftime("%d/%m/%Y"), t.get_jenis_display(), t.kategori.nama, float(t.nominal), t.get_metode_display(), t.keterangan, t.referensi, str(t.created_by)])
        filename = f"laporan_{scope}_{masjid.slug}_{date.today()}.xlsx"
        response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        wb.save(response)
        return response

    if format == "pdf":
        query = request.GET.copy()
        query["autoprint"] = "1"
        return redirect(f"{reverse(_ctx(request)['urls']['laporan_print'])}?{query.urlencode()}")

    messages.error(request, "Format ekspor tidak didukung.")
    return redirect(_ctx(request)["urls"]["laporan"])


@tenant_required
@scoped_perm("unit")
def unit_list(request):
    scope = _scope(request)
    masjid = request.masjid
    units = MasjidUnit.objects.filter(masjid=masjid)
    return render(request, "finance/unit_list.html", _ctx(request, units=units))


@tenant_required
@scoped_perm("unit")
def unit_tambah(request):
    scope = _scope(request)
    masjid = request.masjid
    if request.method == "POST":
        form = UnitForm(request.POST, masjid=masjid)
        if form.is_valid():
            u = form.save(commit=False)
            u.masjid = masjid
            u.save()
            messages.success(request, "Unit masjid ditambahkan.")
            return redirect(_ctx(request)["urls"]["pengaturan"])
    else:
        form = UnitForm(masjid=masjid)
    return render(request, "finance/unit_form.html", _ctx(request, form=form, action="Tambah"))


@tenant_required
def pengaturan(request):
    """Pengaturan Keuangan: gabungan Kategori Dana & Unit Masjid (per scope)."""
    scope = _scope(request)
    masjid = request.masjid
    categories = FundCategory.objects.filter(masjid=masjid, scope=scope).order_by("nama")
    units = MasjidUnit.objects.filter(masjid=masjid).order_by("nama")
    return render(request, "finance/pengaturan.html", _ctx(request, categories=categories, units=units))


@tenant_required
@scoped_perm("reports")
def dana_summary(request):
    """Kompatibilitas: halaman lama tetap berfungsi (Rekap Dana kini juga ada sebagai tab di Laporan)."""
    scope = _scope(request)
    masjid = request.masjid
    qs = _tx_qs(masjid, scope).filter(is_void=False)

    kategori_rows = []
    per_kategori = qs.values("kategori__nama", "kategori__jenis").annotate(
        masuk=Sum("nominal", filter=Q(jenis="masuk")),
        keluar=Sum("nominal", filter=Q(jenis="keluar")),
    ).order_by("kategori__nama")
    for row in per_kategori:
        masuk, keluar = row["masuk"] or 0, row["keluar"] or 0
        kategori_rows.append({
            "nama": row["kategori__nama"],
            "jenis": dict(FundCategory.JENIS_CHOICES).get(row["kategori__jenis"], row["kategori__jenis"]),
            "masuk": masuk, "keluar": keluar, "saldo": masuk - keluar,
        })

    unit_rows = []
    per_unit = qs.values("unit__nama").annotate(
        masuk=Sum("nominal", filter=Q(jenis="masuk")),
        keluar=Sum("nominal", filter=Q(jenis="keluar")),
    ).order_by("unit__nama")
    for row in per_unit:
        masuk, keluar = row["masuk"] or 0, row["keluar"] or 0
        unit_rows.append({
            "nama": row["unit__nama"] or "Tanpa unit",
            "masuk": masuk, "keluar": keluar, "saldo": masuk - keluar,
        })

    total_masuk = qs.filter(jenis="masuk").aggregate(s=Sum("nominal"))["s"] or 0
    total_keluar = qs.filter(jenis="keluar").aggregate(s=Sum("nominal"))["s"] or 0
    return render(request, "finance/dana_summary.html", _ctx(request,
        kategori_rows=kategori_rows, unit_rows=unit_rows,
        total_masuk=total_masuk, total_keluar=total_keluar, saldo=total_masuk - total_keluar,
    ))


@tenant_required
@scoped_perm("reports")
def anggaran_list(request):
    scope = _scope(request)
    masjid = request.masjid
    bulan = _bulan_parse(request.GET.get("bulan"))
    bulan_berikutnya = (bulan.replace(day=28) + timedelta(days=4)).replace(day=1)

    rows = []
    for budget in Budget.objects.filter(masjid=masjid, scope=scope, periode=bulan).select_related("kategori"):
        realisasi = _tx_qs(masjid, scope).filter(
            is_void=False, kategori=budget.kategori, jenis=budget.jenis,
            tanggal__gte=bulan, tanggal__lt=bulan_berikutnya,
        ).aggregate(s=Sum("nominal"))["s"] or 0
        persen = round(float(realisasi) / float(budget.nominal) * 100) if budget.nominal else 0
        rows.append({"obj": budget, "realisasi": realisasi, "persen": persen, "bar": min(persen, 100), "selisih": budget.nominal - realisasi})

    return render(request, "finance/anggaran_list.html", _ctx(request,
        rows=rows, bulan=bulan,
        total_anggaran=sum((r["obj"].nominal for r in rows), 0),
        total_realisasi=sum((r["realisasi"] for r in rows), 0),
    ))


@tenant_required
@scoped_perm("categories", require_full=True)
def anggaran_tambah(request):
    scope = _scope(request)
    masjid = request.masjid
    if request.method == "POST":
        form = BudgetForm(request.POST, masjid=masjid, scope=scope)
        if form.is_valid():
            budget = form.save(commit=False)
            budget.masjid = masjid
            budget.scope = scope
            budget.created_by = request.user
            budget.save()
            messages.success(request, "Anggaran berhasil disimpan.")
            return redirect(_ctx(request)["urls"]["anggaran_list"])
    else:
        form = BudgetForm(masjid=masjid, scope=scope)
    return render(request, "finance/anggaran_form.html", _ctx(request, form=form, action="Tambah"))


@tenant_required
@scoped_perm("categories", require_full=True)
def anggaran_edit(request, pk):
    scope = _scope(request)
    masjid = request.masjid
    budget = get_object_or_404(Budget, pk=pk, masjid=masjid, scope=scope)
    if request.method == "POST":
        form = BudgetForm(request.POST, instance=budget, masjid=masjid, scope=scope)
        if form.is_valid():
            form.save()
            messages.success(request, "Anggaran diperbarui.")
            return redirect(_ctx(request)["urls"]["anggaran_list"])
    else:
        form = BudgetForm(instance=budget, masjid=masjid, scope=scope)
    return render(request, "finance/anggaran_form.html", _ctx(request, form=form, action="Ubah", objek=budget))
