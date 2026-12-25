from datetime import datetime, time as dtime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.http import HttpResponse, JsonResponse
from django.utils import timezone

from accounts.permissions import can_edit, has_perm
from dashboard.models import DashboardWidget
from finance.models import Transaction
from mosques.models import Masjid, Membership
from worship.models import KajianEvent, PrayerTime, RawatibSchedule
from worship.services import hijri_date, status_sholat_saat_ini

URUTAN_SHOLAT = [("subuh", "Subuh"), ("dzuhur", "Dzuhur"), ("ashar", "Ashar"), ("maghrib", "Maghrib"), ("isya", "Isya")]
MENIT_SOROT_WAKTU = 20
MENIT_IMAM_BERLANGSUNG = 20


# ---------------------------------------------------------------------------
# Katalog widget dashboard. Tiap widget punya fungsi `allowed(user, masjid)`.
# Widget "umum" (kalender/astronomi/keuangan) tersedia; sisanya sesuai peran.
# ---------------------------------------------------------------------------
def _w(icon, label, url, perm=None, umum=False):
    return {"icon": icon, "label": label, "url": url, "perm": perm, "umum": umum}


def _widget_catalog(masjid):
    """Daftar widget yang mungkin tampil untuk masjid ini (id -> definisi)."""
    return {
        # --- Widget umum (semua pengguna) ---
        "kalender": _w("fa-regular fa-calendar-days", "Kalender", "astronomy:kalender", umum=True),
        "kiblat": _w("fa-solid fa-compass", "Kiblat", "astronomy:kiblat", umum=True),
        "jadwal_sholat": _w("fa-solid fa-clock", "Jadwal Sholat", "worship:jadwal_list", perm="worship.schedules"),
        # --- Ibadah / petugas ---
        "jadwal_imam": _w("fa-solid fa-calendar-check", "Jadwal Imam", "worship:imam", perm="worship.schedules"),
        "petugas": _w("fa-solid fa-users", "Data Petugas", "worship:officers", perm="worship.officers"),
        "berhalangan": _w("fa-solid fa-triangle-exclamation", "Lapor Berhalangan", "worship:availability_list", perm="worship.report_unavailable"),
        "khutbah": _w("fa-solid fa-book-open-reader", "Naskah Khutbah", "worship:khutbah_list", perm="worship.khutbah"),
        "kajian": _w("fa-solid fa-graduation-cap", "Agenda Kajian", "worship:kajian_list", perm="worship.kajian"),
        "kalkulator": _w("fa-solid fa-calculator", "Kalkulator", "worship:kalkulator", umum=True),
        "astronomi": _w("fa-solid fa-star-and-crescent", "Astronomi", "astronomy:dashboard", umum=True),
        # --- Keuangan ---
        "keuangan_masjid": _w("fa-solid fa-wallet", "Keuangan Masjid", "finance:index", perm="finance.transactions"),
        "keuangan_wakaf": _w("fa-solid fa-hand-holding-heart", "Keuangan Wakaf", "finance_wakaf:dashboard", perm="finance_wakaf.transactions"),
        # --- Manajemen ---
        "kelola_pengurus": _w("fa-solid fa-user-gear", "Kelola Pengurus", "mosques:members", perm="mosque.manage_members"),
        "profil_masjid": _w("fa-solid fa-mosque", "Profil Masjid", None),
    }


def _resolve_url(masjid, url_name):
    """Terjemahkan nama url (dengan argumen masjid bila perlu)."""
    from django.urls import NoReverseMatch, reverse

    if url_name is None:
        return f"/m/{masjid.slug}/"
    try:
        return reverse(url_name)
    except NoReverseMatch:
        try:
            return reverse(url_name, args=[masjid.slug])
        except Exception:
            return "#"


def _available_widgets(user, masjid):
    """Widget yang boleh tampil untuk user ini (berdasarkan izin)."""
    from accounts.permissions import permission_level

    catalog = _widget_catalog(masjid)
    out = {}
    for wid, w in catalog.items():
        if w["umum"]:
            out[wid] = w
        elif w["perm"]:
            if w["perm"] == "mosque.manage_members":
                if permission_level(user, w["perm"], masjid) == "full":
                    out[wid] = w
            elif permission_level(user, w["perm"], masjid) is not None:
                out[wid] = w
    return out


def _default_widgets(available_ids):
    """Widget default: utamakan yang umum + beberapa inti."""
    pref_order = ["kalender", "kiblat", "jadwal_sholat", "jadwal_imam", "keuangan_masjid",
                  "khutbah", "kajian", "kalkulator", "astronomi", "petugas", "berhalangan",
                  "keuangan_wakaf", "kelola_pengurus"]
    return [w for w in pref_order if w in available_ids]


def _user_widgets(user, masjid):
    """Widget final yang ditampilkan untuk user (list {id, icon, label, url})."""
    available = _available_widgets(user, masjid)
    pref = DashboardWidget.get_for(user)
    chosen = [w for w in (pref.widgets or []) if w in available]
    if not chosen:
        chosen = _default_widgets(list(available.keys()))
    # fallback bila kosong total
    if not chosen:
        chosen = list(available.keys())
    result = []
    for wid in chosen:
        w = available[wid]
        result.append({
            "id": wid, "icon": w["icon"], "label": w["label"],
            "url": _resolve_url(masjid, w["url"]),
        })
    return result

def home(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    # Beranda selalu menuju dasbor masjid aktif, termasuk untuk superadmin.
    # Dasbor platform tetap bisa diakses lewat menu Platform.
    active_masjid = getattr(request, "masjid", None)
    if active_masjid is not None:
        return redirect("dashboard:masjid", slug=active_masjid.slug)
    if request.user.is_platform_admin:
        return redirect("platforms:dashboard")
    return redirect("accounts:no_access")


@login_required
def masjid(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    if not request.user.is_platform_admin:
        membership = Membership.objects.filter(user=request.user, masjid=masjid, status="aktif").first()
        if not membership:
            return render(request, "accounts/no_access.html", status=403)

    today = timezone.localdate()
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=today).first()
    if not jadwal:
        from worship.services import refresh_jadwal_harian

        jadwal = refresh_jadwal_harian(masjid, today)
    prayer_status = status_sholat_saat_ini(masjid, today) if jadwal else None
    now_min = _menit_sekarang()

    next_target = None
    if prayer_status and prayer_status.get("next"):
        hh, mm = map(int, prayer_status["next"][1].split(":"))
        next_target = timezone.make_aware(datetime.combine(today, dtime(hh, mm)))

    prayer_strip = []
    if jadwal:
        for key, label in URUTAN_SHOLAT:
            value = getattr(jadwal, key)
            prayer_strip.append({
                "key": key,
                "label": label,
                "time": value.strftime("%H:%M") if value else "-",
                "is_now": _dalam_jendela(value, now_min),
            })

    def ringkasan_keuangan(scope, permission):
        if not has_perm(request.user, permission, masjid):
            return None
        qs = Transaction.objects.filter(masjid=masjid, is_void=False, scope=scope)
        masuk = qs.filter(jenis="masuk").aggregate(v=Sum("nominal"))["v"] or 0
        keluar = qs.filter(jenis="keluar").aggregate(v=Sum("nominal"))["v"] or 0
        bulan_masuk = qs.filter(jenis="masuk", tanggal__gte=today.replace(day=1)).aggregate(v=Sum("nominal"))["v"] or 0
        return {"masuk": masuk, "keluar": keluar, "saldo": masuk - keluar, "bulan_masuk": bulan_masuk}

    keuangan_masjid = ringkasan_keuangan("masjid", "finance.reports")
    keuangan_wakaf = ringkasan_keuangan("wakaf", "finance_wakaf.reports")

    petugas_hari_ini = []
    if has_perm(request.user, "worship.schedules", masjid):
        # Satu sumber kebenaran: Kalender Imam (mesin aturan), bukan RawatibSchedule manual.
        from worship import imam_rules

        label_status = {
            "hadir": "Hadir", "digantikan": "Digantikan", "darurat": "Darurat",
            "menunggu_badal": "Menunggu Badal", "terjadwal": "Terjadwal",
        }
        for row in imam_rules.baris_harian(masjid, today):
            imam = row.get("imam_tampil") or row.get("imam")
            petugas_hari_ini.append({
                "waktu": row["waktu"],
                "jam": row.get("jam"),
                "nama": imam.nama if imam else "Belum diatur",
                "status": row.get("status", "terjadwal"),
                "status_label": label_status.get(row.get("status", "terjadwal"), "Terjadwal"),
                "sumber": row.get("label", ""),
                "jumat": bool(row.get("jumat")),
                "khotib": row.get("khotib").nama if row.get("khotib") else "",
                "muadzin": row.get("muadzin").nama if row.get("muadzin") else "",
                "nonaktif": row.get("nonaktif", ""),
            })

    imam_berlangsung = None
    jumat_terdekat = None
    imam_map = {}
    imam_map_json = "[]"
    if has_perm(request.user, "worship.schedules", masjid):
        imam_berlangsung = _imam_berlangsung(masjid, today, jadwal)
        jumat_terdekat = _jumat_terdekat(masjid, today)
        from worship import imam_rules as _ir
        for row in _ir.baris_harian(masjid, today):
            im = row.get("imam_tampil") or row.get("imam")
            imam_map[row["waktu"]] = im.nama if im else "Belum diatur"
        if jadwal:
            import json as _json
            imam_map_json = _json.dumps([
                {
                    "key": key, "label": label,
                    "time": getattr(jadwal, key).strftime("%H:%M") if getattr(jadwal, key) else "",
                    "imam": imam_map.get(label, "Belum diatur"),
                }
                for key, label in URUTAN_SHOLAT
            ])

    kajian_mendatang = []
    if has_perm(request.user, "worship.kajian", masjid):
        kajian_mendatang = KajianEvent.objects.filter(
            masjid=masjid, status="terbit", mulai__gte=timezone.now()
        ).order_by("mulai")[:3]

    context = {
        "masjid": masjid,
        "aktif_anggota": masjid.anggota.filter(status="aktif"),
        "today": today,
        "hijri": hijri_date(today),
        "jadwal": jadwal,
        "prayer_status": prayer_status,
        "prayer_strip": prayer_strip,
        "next_target": next_target,
        "keuangan": keuangan_masjid,
        "keuangan_masjid": keuangan_masjid,
        "keuangan_wakaf": keuangan_wakaf,
        "petugas_hari_ini": petugas_hari_ini,
        "imam_berlangsung": imam_berlangsung,
        "imam_map": imam_map,
        "imam_map_json": imam_map_json,
        "jam_sekarang": timezone.localtime().strftime("%H:%M"),
        "jumat_terdekat": jumat_terdekat,
        "kajian_mendatang": kajian_mendatang,
        "pengumuman": masjid.pengumuman.filter(status="terbit").order_by("-published_at", "-created_at")[:3],
        "widgets": _user_widgets(request.user, masjid),
    }
    return render(request, "dashboard/masjid.html", context)


def _menit_sekarang(now=None):
    now = now or timezone.localtime()
    return now.hour * 60 + now.minute


@login_required
def status_jadwal(request, slug):
    """Endpoint JSON: sorot waktu sholat & imam berlangsung, agar UI ikut berubah tanpa refresh."""
    masjid = get_object_or_404(Masjid, slug=slug)
    if not request.user.is_platform_admin:
        if not Membership.objects.filter(user=request.user, masjid=masjid, status="aktif").exists():
            return JsonResponse({"error": "forbidden"}, status=403)

    today = timezone.localdate()
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=today).first()
    if not jadwal:
        from worship.services import refresh_jadwal_harian

        jadwal = refresh_jadwal_harian(masjid, today)
    now = timezone.localtime()
    payload = {
        "sekarang": now.strftime("%H:%M"),
        "tanggal": today.isoformat(),
        "jadwal_ada": bool(jadwal),
        "strip": [],
        "imam": None,
    }
    if jadwal:
        now_min = _menit_sekarang(now)
        for key, label in URUTAN_SHOLAT:
            value = getattr(jadwal, key)
            payload["strip"].append({
                "key": key,
                "label": label,
                "time": value.strftime("%H:%M") if value else "-",
                "is_now": _dalam_jendela(value, now_min),
            })
        if has_perm(request.user, "worship.schedules", masjid):
            imam = _imam_berlangsung(masjid, today, jadwal, now=now)
            if imam:
                payload["imam"] = {
                    "label": imam["label"],
                    "nama": imam["nama"],
                    "status": imam["status"],
                    "jam": imam["jam"],
                    "jam_label": imam["jam_label"],
                    "badal": imam["badal"],
                }
    return JsonResponse(payload)


@login_required
def widget_settings(request, slug):
    """Kelola widget dashboard: pilih widget sesuai peran."""
    masjid = get_object_or_404(Masjid, slug=slug)
    if not request.user.is_platform_admin:
        if not Membership.objects.filter(user=request.user, masjid=masjid, status="aktif").exists():
            return render(request, "accounts/no_access.html", status=403)

    available = _available_widgets(request.user, masjid)
    pref = DashboardWidget.get_for(request.user)

    if request.method == "POST":
        picked = request.POST.getlist("widgets")
        # hanya simpan widget yang diizinkan, urut sesuai kiriman
        valid = [w for w in picked if w in available]
        pref.widgets = valid
        pref.save()
        messages.success(request, "Widget dashboard diperbarui.")
        return redirect("dashboard:masjid", slug=masjid.slug)

    chosen = [w for w in (pref.widgets or []) if w in available]
    if not chosen:
        chosen = _default_widgets(list(available.keys()))

    # Susun daftar untuk template: semua widget tersedia + status terpilih.
    items = []
    for wid, w in available.items():
        items.append({
            "id": wid, "label": w["label"], "icon": w["icon"],
            "selected": wid in chosen,
            "umum": w["umum"],
        })
    return render(request, "dashboard/widget_settings.html", {
        "masjid": masjid, "items": items,
    })


def _dalam_jendela(jam, now_min, menit=20):
    """True selama 20 menit pertama sejak waktu sholat (sorot kuning)."""
    if not jam:
        return False
    mulai = jam.hour * 60 + jam.minute
    return mulai <= now_min < mulai + menit


def _imam_berlangsung(masjid, today, jadwal, now=None):
    """Imam sholat yang sedang berlangsung (maks 20 menit sejak masuk waktu);
    setelah itu atau sebelum waktu masuk, tampilkan imam sholat berikutnya."""
    from worship import imam_rules

    if not jadwal:
        return None
    now = now or timezone.localtime()
    now_min = _menit_sekarang(now)
    urutan = [(key, label, getattr(jadwal, key)) for key, label in URUTAN_SHOLAT]
    urutan = [(k, l, j) for k, l, j in urutan if j]

    current = None
    for key, label, jam in urutan:
        mulai = jam.hour * 60 + jam.minute
        if mulai <= now_min < mulai + MENIT_IMAM_BERLANGSUNG:
            current = (key, label, jam)
    status = "berlangsung"
    jam_label = "Sejak"
    if current is None:
        nxt = next(((k, l, j) for k, l, j in urutan if (j.hour * 60 + j.minute) > now_min), None)
        if nxt is None:
            # setelah Isya lewat 20 menit: kembali ke Subuh (hari berikutnya)
            nxt = urutan[0] if urutan else None
        current = nxt
        status = "berikutnya"
        jam_label = "Mulai"
    if current is None:
        return None

    rows = imam_rules.baris_harian(masjid, today)
    row = next((r for r in rows if r["waktu"] == current[1]), None)
    if not row:
        return None
    imam = row.get("imam_tampil") or row.get("imam")
    hasil = {
        "label": current[1],
        "nama": imam.nama if imam else "Belum diatur",
        "status": status,
        "jam": current[2].strftime("%H:%M"),
        "jam_label": jam_label,
        "sumber": row.get("label", ""),
        "badal": row.get("status") in ("digantikan", "darurat"),
        "mulai": current[2].hour * 60 + current[2].minute,
    }
    if status == "berlangsung":
        idx = next((i for i, (k, l, j) in enumerate(urutan) if k == current[0]), None)
        if idx is not None:
            nxt = urutan[idx + 1] if idx + 1 < len(urutan) else urutan[0]
            nrow = next((r for r in rows if r["waktu"] == nxt[1]), None)
            nimam = (nrow.get("imam_tampil") or nrow.get("imam")) if nrow else None
            hasil["next"] = {
                "label": nxt[1],
                "nama": nimam.nama if nimam else "Belum diatur",
                "jam": nxt[2].strftime("%H:%M"),
            }
    return hasil


def _jumat_terdekat(masjid, today):
    from worship.models import FridaySchedule

    js = (FridaySchedule.objects.filter(masjid=masjid, tanggal__gte=today)
          .select_related("imam", "khotib", "muadzin").order_by("tanggal").first())
    if not js:
        return None
    selisih = (js.tanggal - today).days
    if selisih == 0:
        badge = "Hari ini"
    elif selisih == 1:
        badge = "Besok"
    else:
        badge = f"{selisih} hari lagi"
    return {"jadwal": js, "badge": badge, "hari_ini": selisih == 0}


# --- /app/ routes mapping to module URLs, with active tenant slug kept in session ---

def _slug(request):
    from mosques.models import Masjid
    from django.contrib.auth import get_user_model

    user = request.user
    if user.is_authenticated:
        membership = Membership.objects.filter(user=user, status="aktif", masjid__status="aktif").select_related("masjid").first()
        if membership:
            request.session["active_masjid_id"] = membership.masjid_id
            return membership.masjid.slug
        if user.is_platform_admin:
            active_id = request.session.get("active_masjid_id")
            if active_id:
                m = Masjid.objects.filter(pk=active_id).first()
                if m:
                    return m.slug
            m = Masjid.objects.first()
            return m.slug if m else "attau-bah"
    return "attau-bah"


def masjid_profile_redirect(request):
    return redirect("mosques:detail", slug=_slug(request))


def members_redirect(request):
    return redirect("mosques:members", slug=_slug(request))


def announcements_redirect(request):
    return redirect("mosques:announcements", slug=_slug(request))


def archive_redirect(request):
    return redirect("mosques:archive", slug=_slug(request))


def keuangan_redirect(request):
    return redirect("finance:dashboard")


def keuangan_laporan_redirect(request):
    return redirect("finance:laporan")


def keuangan_transaksi_redirect(request):
    return redirect("finance:transaksi_list")


def keuangan_kategori_redirect(request):
    return redirect("finance:kategori_list")


def keuangan_unit_redirect(request):
    return redirect("finance:unit_list")


def ibadah_redirect(request):
    return redirect("worship:dashboard")


def jadwal_sholat_redirect(request):
    return redirect("worship:jadwal_list")


def petugas_redirect(request):
    return redirect("worship:officers")


def rawatib_redirect(request):
    return redirect("worship:rawatib_list")


def berhalangan_redirect(request):
    return redirect("worship:availability_list")


def khutbah_redirect(request):
    return redirect("worship:khutbah_list")


def kajian_redirect(request):
    return redirect("worship:kajian_list")


def notifikasi_redirect(request):
    return redirect("notifications:center")
