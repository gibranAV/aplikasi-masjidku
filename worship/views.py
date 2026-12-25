from datetime import date, datetime, time as dtime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import permission_required, tenant_required
from accounts.permissions import can_edit
from notifications.services import notify, notify_platform_admins
from worship import imam_rules, kalkulator as kalk, khutbah_blocks
from worship.forms import AvailabilityForm, FridayScheduleForm, ImamRuleForm, KajianEditorForm, KajianForm, KhutbahForm, OfficerForm, RawatibForm, officer_pemakaian
from worship.models import AvailabilityReport, FridaySchedule, ImamOverrideLog, KajianEvent, Khutbah, OfficerProfile, PrayerTime, RawatibSchedule
from worship.services import hijri_date, qibla_direction, refresh_jadwal_harian, status_sholat_saat_ini
from worship import services


def _parse_date(val):
    try:
        return datetime.strptime(val, "%Y-%m-%d").date() if val else None
    except ValueError:
        return None


@tenant_required
def kiblat(request):
    """Kompatibilitas URL lama: /ibadah/kiblat/ -> Dashboard Astronomi.
    """
    return redirect("astronomy:kiblat")


@tenant_required
def kalkulator(request):
    """Menu Kalkulator Ibadah: modul Zakat (nisab rata-rata emas 3 bulan) & Waris."""
    masjid = request.masjid
    modul = request.GET.get("modul", "zakat")
    if modul not in ("zakat", "waris"):
        modul = "zakat"

    nisab = kalk.nisab_aktif()
    nisab_ctx = None
    if nisab:
        nisab_ctx = dict(nisab)
        nisab_ctx["spark"] = kalk.sparkline_svg(nisab.get("series") or [])

    ctx = {"masjid": masjid, "modul": modul, "nisab": nisab_ctx}

    if modul == "zakat":
        jenis = request.GET.get("jenis", "penghasilan")
        if jenis not in ("penghasilan", "perusahaan", "perdagangan", "emas"):
            jenis = "penghasilan"
        # sub-jenis perusahaan: jasa / dagang
        ptype = request.POST.get("ptype") or request.GET.get("ptype") or "jasa"
        if ptype not in ("jasa", "dagang"):
            ptype = "jasa"
        ctx.update({"jenis": jenis, "ptype": ptype, "form": {}, "hasil": None})
        if request.method == "POST" and nisab:
            if jenis == "penghasilan":
                hasil = kalk.hitung_zakat("penghasilan", {
                    "gaji": kalk.num(request.POST.get("gaji")),
                    "lain": kalk.num(request.POST.get("lain")),
                }, nisab)
                ctx["hasil"] = {**hasil, "label": "Zakat penghasilan", "unit_nisab": "bulanan"}
            elif jenis == "perusahaan":
                if ptype == "jasa":
                    hasil = kalk.hitung_zakat("perusahaan_jasa", {"bruto": kalk.num(request.POST.get("bruto"))}, nisab)
                    ctx["hasil"] = {**hasil, "label": "Zakat perusahaan · Jasa", "unit_nisab": "tahunan"}
                else:
                    hasil = kalk.hitung_zakat("perusahaan_dagang", {
                        "aktiva": kalk.num(request.POST.get("aktiva")),
                        "pasiva": kalk.num(request.POST.get("pasiva")),
                    }, nisab)
                    ctx["hasil"] = {**hasil, "label": "Zakat perusahaan · Dagang/Industri", "unit_nisab": "tahunan"}
            elif jenis == "perdagangan":
                hasil = kalk.hitung_zakat("perdagangan", {
                    "aset": kalk.num(request.POST.get("aset")),
                    "laba": kalk.num(request.POST.get("laba")),
                }, nisab)
                ctx["hasil"] = {**hasil, "label": "Zakat perdagangan", "unit_nisab": "tahunan"}
            elif jenis == "emas":
                hasil = kalk.hitung_zakat("emas", {
                    "gram": kalk.num(request.POST.get("gram")),
                    "harga": kalk.num(request.POST.get("harga")),
                }, nisab)
                ctx["hasil"] = {**hasil, "label": "Zakat emas", "unit_nisab": "gram"}
            if ctx.get("hasil"):
                h = ctx["hasil"]
                h["zakat_rp"] = kalk.rupiah(h["zakat"])
                h["dasar_rp"] = kalk.rupiah(h["dasar"])
                if h.get("unit_nisab") == "gram":
                    h["nisab_rp"] = "%d gram" % h["nisab_gram"]
                else:
                    h["nisab_rp"] = kalk.rupiah(h["nisab"])
                h["unit_label"] = {"bulanan": "per bulan", "tahunan": "per tahun", "gram": "gram"}.get(h.get("unit_nisab"), "")
            ctx["form"] = {k: request.POST.get(k, "") for k in request.POST}
    else:
        form = {k: request.POST.get(k, "") for k in request.POST} if request.method == "POST" else {}
        hasil = None
        if request.method == "POST":
            harta = kalk.num(request.POST.get("harta"))
            hak = [kalk.num(request.POST.get(k)) for k in ("hak1", "hak2", "hak3", "hak4")]
            counts = {k: int(kalk.num(request.POST.get(k))) for k in kalk.ALL_HEIRS}
            hasil = kalk.hitung_waris(harta, hak, counts)
            if not hasil.get("errors"):
                hasil["base_rp"] = kalk.rupiah(hasil["base"])
                for r in hasil["rows"]:
                    r["amount_rp"] = kalk.rupiah(r.get("amount", 0))
                    r["total_rp"] = kalk.rupiah(r.get("total", 0))
                hasil["sisa_rp"] = kalk.rupiah(hasil.get("sisa", 0))
        ctx.update({"form": form, "hasil": hasil, "waris_fields": kalk.WARIS_FIELDS})
    return render(request, "worship/kalkulator.html", ctx)


def _petugas_hari_ini(masjid, today, jadwal, now=None):
    """Baris 'Petugas Hari Ini' untuk dasbor, sumber: Kalender Imam (imam_rules.baris_harian)."""
    now = now or timezone.localtime()
    now_min = now.hour * 60 + now.minute
    jam_fields = {"Subuh": "subuh", "Dzuhur": "dzuhur", "Ashar": "ashar", "Maghrib": "maghrib", "Isya": "isya"}
    jam_list = []
    if jadwal:
        for key in jam_fields.values():
            v = getattr(jadwal, key, None)
            if v:
                jam_list.append(v.hour * 60 + v.minute)
    # waktu sholat berikutnya: yang terkecil > sekarang; bila tidak ada (setelah Isya) -> Subuh
    candidates = [m for m in jam_list if m > now_min]
    next_min = min(candidates) if candidates else (min(jam_list) if jam_list else None)

    rows = imam_rules.baris_harian(masjid, today)
    items = []
    for r in rows:
        waktu = r["waktu"]
        jam_time = getattr(jadwal, jam_fields[waktu], None) if jadwal else None
        if jam_time is None:
            jam_time = r.get("jam")
        sisa = None
        if jam_time is not None:
            target = timezone.make_aware(datetime.combine(today, jam_time))
            sisa = int((target - now).total_seconds() // 60)
        is_now = sisa is not None and -20 < sisa <= 0
        tm = (jam_time.hour * 60 + jam_time.minute) if jam_time is not None else None
        is_next = (not is_now) and tm is not None and tm == next_min and tm > now_min
        if next_min is not None and not candidates and tm == next_min:  # setelah Isya -> berikutnya Subuh esok
            is_next = True
        ov = r.get("override")
        is_badal = bool(ov and ov.status in ("digantikan", "darurat") and ov.imam_badal_id)
        utama = r.get("imam")
        badal = ov.imam_badal if is_badal else None
        tampil = badal if badal else utama
        khotib = r.get("khotib")
        muadzin = r.get("muadzin")
        items.append({
            "waktu": waktu,
            "jam": jam_time.strftime("%H:%M") if jam_time else "--:--",
            "sumber": r.get("label", ""),
            "status": r.get("status", "terjadwal"),
            "nama": tampil.nama if tampil else "Belum diatur",
            "utama": utama.nama if utama else "",
            "badal": badal.nama if badal else "",
            "alasan": ov.alasan if (ov and ov.status != "hadir" and ov.alasan) else "",
            "is_now": is_now,
            "is_next": is_next,
            "is_jumat": bool(r.get("jumat")),
            "khotib": khotib.nama if khotib else "",
            "muadzin": muadzin.nama if muadzin else "",
            "waktu_key": waktu.lower(),
        })
    ringkas = {
        "total": len(items),
        "hadir": sum(1 for x in items if x["status"] == "hadir"),
        "badal": sum(1 for x in items if x["status"] in ("digantikan", "darurat")),
        "menunggu": sum(1 for x in items if x["status"] == "menunggu_badal"),
    }
    return items, ringkas


@tenant_required
@permission_required("worship.schedules")
def dashboard(request):
    masjid = request.masjid
    today = timezone.localdate()
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=today).first()
    if not jadwal:
        jadwal = refresh_jadwal_harian(masjid, today)
    status = status_sholat_saat_ini(masjid, today) if jadwal else None
    officers = OfficerProfile.objects.filter(masjid=masjid, is_active=True)
    now = timezone.localtime()
    petugas_hari_ini, petugas_ringkas = ([], {}) if not jadwal else _petugas_hari_ini(masjid, today, jadwal, now=now)
    khutbah = Khutbah.objects.filter(masjid=masjid, status="terbit").order_by("-tanggal")[:5]
    kajian = KajianEvent.objects.filter(masjid=masjid, status="terbit", mulai__gte=timezone.now()).order_by("mulai")[:5]
    return render(request, "worship/dashboard.html", {
        "masjid": masjid, "jadwal": jadwal, "status": status, "officers": officers,
        "petugas_hari_ini": petugas_hari_ini, "petugas_ringkas": petugas_ringkas,
        "khutbah": khutbah, "kajian": kajian,
    })


@tenant_required
def pengaturan(request):
    """Pengaturan jadwal sholat (sudut Subuh/Isya, ihtiyati) per masjid."""
    from astronomy.models import AstronomySetting

    masjid = request.masjid
    setting = AstronomySetting.get_for(masjid)
    saved = False
    if request.method == "POST":
        setting.subuh_angle = _dec(request.POST.get("subuh_angle"), -20)
        setting.isya_angle = _dec(request.POST.get("isya_angle"), -18)
        setting.ihtiyati_menit = _int(request.POST.get("ihtiyati_menit"), 2)
        setting.save()
        saved = True
    return render(request, "worship/pengaturan.html", {
        "masjid": masjid,
        "setting": setting,
        "saved": saved,
    })


def _dec(val, default):
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _int(val, default):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


@tenant_required
@permission_required("worship.schedules", require_full=True)
def jadwal_refresh(request):
    masjid = request.masjid
    tanggal = _parse_date(request.GET.get("tanggal")) or timezone.localdate()
    jadwal = refresh_jadwal_harian(masjid, tanggal)
    if jadwal:
        messages.success(request, f"Jadwal sholat {jadwal.tanggal} diperbarui dari hisab falak.")
    else:
        messages.error(request, "Gagal memperbarui jadwal sholat. Pastikan koordinat masjid lengkap dan internet aktif.")
    return redirect(f"{reverse('worship:jadwal_list')}?tanggal={tanggal.isoformat()}")


@tenant_required
@permission_required("worship.schedules")
def jadwal_list(request):
    masjid = request.masjid
    today = timezone.localdate()
    tanggal = _parse_date(request.GET.get("tanggal")) or today
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=tanggal).first()
    if not jadwal and tanggal == today:
        jadwal = refresh_jadwal_harian(masjid, tanggal)
    status = status_sholat_saat_ini(masjid, tanggal) if (jadwal and tanggal == today) else None

    times = []
    if jadwal:
        next_key = None
        if status and status.get("next"):
            next_key = status["next"][0] if status["next"] else None
        for key, label in [
            ("imsak", "Imsak"), ("subuh", "Subuh"), ("terbit", "Terbit"), ("dhuha", "Dhuha"),
            ("dzuhur", "Dzuhur"), ("ashar", "Ashar"), ("maghrib", "Maghrib"), ("isya", "Isya"),
        ]:
            value = getattr(jadwal, key)
            if value:
                times.append({"key": key, "label": label, "time": value.strftime("%H:%M"), "is_next": key == next_key})

    next_target = None
    if status and status.get("next"):
        hh, mm = map(int, status["next"][1].split(":"))
        next_target = timezone.make_aware(datetime.combine(tanggal, dtime(hh, mm)))

    return render(request, "worship/jadwal_list.html", {
        "masjid": masjid,
        "jadwal": jadwal,
        "tanggal": tanggal,
        "today": today,
        "hijri": hijri_date(tanggal),
        "status": status,
        "times": times,
        "next_target": next_target,
        "prev_date": PrayerTime.objects.filter(masjid=masjid, tanggal__lt=tanggal).order_by("-tanggal").first(),
        "next_date": PrayerTime.objects.filter(masjid=masjid, tanggal__gt=tanggal).order_by("tanggal").first(),
    })


@tenant_required
@permission_required("worship.schedules", require_full=True)
def jadwal_edit(request, pk):
    masjid = request.masjid
    jadwal = get_object_or_404(PrayerTime, pk=pk, masjid=masjid)
    times = ["imsak", "subuh", "terbit", "dhuha", "dzuhur", "ashar", "maghrib", "isya"]
    if request.method == "POST":
        for field in times:
            val = request.POST.get(field)
            if val:
                parts = val.split(":")
                setattr(jadwal, field, f"{parts[0]}:{parts[1]}:00")
        jadwal.source = "manual"
        jadwal.fetched_at = timezone.now()
        jadwal.save()
        messages.success(request, "Jadwal sholat diperbarui secara manual.")
        return redirect(f"{reverse('worship:jadwal_list')}?tanggal={jadwal.tanggal.isoformat()}")
    time_inputs = []
    for field in times:
        value = getattr(jadwal, field)
        time_inputs.append({"key": field, "label": field.upper(), "value": value.strftime("%H:%M") if value else ""})
    return render(request, "worship/jadwal_edit.html", {"masjid": masjid, "jadwal": jadwal, "time_inputs": time_inputs})


def _audit(request, aksi, objek="", objek_id="", ringkasan="", data_sebelum=None, data_sesudah=None):
    """Catat aksi ibadah ke AuditLog (finance.models.AuditLog)."""
    from finance.models import AuditLog

    user = request.user if getattr(request.user, "is_authenticated", False) else None
    AuditLog.objects.create(
        user=user,
        masjid=request.masjid,
        aksi=aksi,
        objek=objek,
        objek_id=str(objek_id or ""),
        ringkasan=ringkasan,
        data_sebelum=data_sebelum or {},
        data_sesudah=data_sesudah or {},
        ip=request.META.get("REMOTE_ADDR"),
    )


def _officer_snapshot(o):
    return {
        "nama": o.nama, "kategori": o.kategori, "peran": o.peran,
        "kontak": o.kontak, "user": o.user.email if o.user_id else None,
        "is_active": o.is_active,
    }


@tenant_required
@permission_required("worship.officers")
def officers_list(request):
    masjid = request.masjid
    kategori = request.GET.get("kategori", "harian")
    if kategori not in ("harian", "jumat"):
        kategori = "harian"
    officers = list(OfficerProfile.objects.filter(masjid=masjid, kategori=kategori).order_by("-is_active", "nama"))
    for o in officers:
        o.dipakai_label = ", ".join(officer_pemakaian(o))
    jumlah = {
        "harian": OfficerProfile.objects.filter(masjid=masjid, kategori="harian").count(),
        "jumat": OfficerProfile.objects.filter(masjid=masjid, kategori="jumat").count(),
    }
    aktif = sum(1 for o in officers if o.is_active)
    return render(request, "worship/officers.html", {
        "masjid": masjid, "officers": officers, "kategori": kategori,
        "jumlah": jumlah, "aktif": aktif,
        "label": "Petugas Harian" if kategori == "harian" else "Petugas Jum'at",
    })


@tenant_required
@permission_required("worship.officers")
def officer_add(request):
    masjid = request.masjid
    kategori = request.GET.get("kategori", "harian")
    if kategori not in ("harian", "jumat"):
        kategori = "harian"
    if request.method == "POST":
        form = OfficerForm(request.POST, request.FILES, masjid=masjid)
        if form.is_valid():
            o = form.save(commit=False)
            o.masjid = masjid
            o.save()
            _audit(request, "petugas_tambah", "OfficerProfile", o.pk,
                   f"Petugas ditambahkan: {o.nama} ({o.get_kategori_display()} · {o.peran_label()})",
                   data_sesudah=_officer_snapshot(o))
            messages.success(request, "Petugas ibadah ditambahkan.")
            return redirect(f"{reverse('worship:officers')}?kategori={o.kategori}")
    else:
        form = OfficerForm(masjid=masjid, initial={"kategori": kategori})
    return render(request, "worship/officer_form.html", {"masjid": masjid, "form": form, "action": "Tambah", "kategori": kategori})


@tenant_required
@permission_required("worship.officers")
def officer_edit(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(OfficerProfile, pk=pk, masjid=masjid)
    if request.method == "POST":
        sebelum = _officer_snapshot(obj)
        form = OfficerForm(request.POST, request.FILES, instance=obj, masjid=masjid)
        if form.is_valid():
            o = form.save()
            _audit(request, "petugas_ubah", "OfficerProfile", o.pk,
                   f"Petugas diubah: {o.nama} ({o.get_kategori_display()} · {o.peran_label()})",
                   data_sebelum=sebelum, data_sesudah=_officer_snapshot(o))
            messages.success(request, "Petugas ibadah diperbarui.")
            return redirect(f"{reverse('worship:officers')}?kategori={o.kategori}")
    else:
        form = OfficerForm(instance=obj, masjid=masjid)
    return render(request, "worship/officer_form.html", {
        "masjid": masjid, "form": form, "action": "Ubah", "objek": obj, "kategori": obj.kategori,
        "dipakai": officer_pemakaian(obj),
    })


@tenant_required
@permission_required("worship.officers")
@require_POST
def officer_toggle(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(OfficerProfile, pk=pk, masjid=masjid)
    lama = obj.is_active
    obj.is_active = not obj.is_active
    obj.save(update_fields=["is_active", "updated_at"])
    _audit(request, "petugas_status", "OfficerProfile", obj.pk,
           f"{obj.nama} {'diaktifkan' if obj.is_active else 'dinonaktifkan'}",
           data_sebelum={"is_active": lama}, data_sesudah={"is_active": obj.is_active})
    messages.success(request, f"{obj.nama} {'diaktifkan' if obj.is_active else 'dinonaktifkan'}.")
    return redirect(f"{reverse('worship:officers')}?kategori={obj.kategori}")


@tenant_required
@permission_required("worship.officers")
@require_POST
def officer_delete(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(OfficerProfile, pk=pk, masjid=masjid)
    kategori = obj.kategori
    dipakai = officer_pemakaian(obj)
    if dipakai:
        messages.error(request, f"{obj.nama} masih dipakai di: {', '.join(dipakai)}. Nonaktifkan saja agar riwayat jadwal tetap utuh.")
        return redirect(f"{reverse('worship:officers')}?kategori={kategori}")
    nama = obj.nama
    sebelum = _officer_snapshot(obj)
    pk_hapus = obj.pk
    user_tertaut = obj.user
    obj.delete()
    _audit(request, "petugas_hapus", "OfficerProfile", pk_hapus,
           f"Petugas dihapus: {nama}", data_sebelum=sebelum)
    # #4: bila akun tertaut tidak punya keanggotaan aktif lain, nonaktifkan akunnya
    if user_tertaut is not None and user_tertaut.is_active:
        dari_mosques = user_tertaut.memberships.filter(status="aktif").exclude(masjid=masjid).exists()
        if not dari_mosques:
            user_tertaut.is_active = False
            user_tertaut.save(update_fields=["is_active"])
            _audit(request, "akun_nonaktif", "User", user_tertaut.pk,
                   f"Akun {user_tertaut.email} dinonaktifkan otomatis karena petugas {nama} dihapus",
                   data_sebelum={"is_active": True}, data_sesudah={"is_active": False})
            messages.info(request, f"Akun tertaut {user_tertaut.email} juga dinonaktifkan.")
    messages.success(request, f"Petugas {nama} dihapus.")
    return redirect(f"{reverse('worship:officers')}?kategori={kategori}")


@tenant_required
@permission_required("worship.schedules")
def rawatib_list(request):
    """Jadwal Petugas Hari Ini — SATU sumber kebenaran: mesin aturan imam (baris_harian).

    Menampilkan 5 waktu sholat hari ini (atau tanggal ?tanggal=) beserta imam,
    sumber aturan, status hadir/badal, dan jam. Read-only; perubahan dilakukan
    lewat tab Imam (badal/aturan) atau halaman Petugas.
    """
    masjid = request.masjid
    today = timezone.localdate()
    tanggal = _parse_date(request.GET.get("tanggal")) or today
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=tanggal).first()
    if not jadwal and tanggal == today:
        jadwal = refresh_jadwal_harian(masjid, tanggal)
    rows = imam_rules.baris_harian(masjid, tanggal)
    petugas = []
    for r in rows:
        imam = r.get("imam_tampil") or r.get("imam")
        petugas.append({
            "waktu": r["waktu"],
            "jam": r.get("jam"),
            "imam": imam,
            "imam_utama": r.get("imam"),
            "status": r.get("status", "terjadwal"),
            "sumber": r.get("label", ""),
            "override": r.get("override"),
            "jumat": bool(r.get("jumat")),
            "khotib": r.get("khotib"),
            "muadzin": r.get("muadzin"),
            "nonaktif": r.get("nonaktif", ""),
        })
    return render(request, "worship/rawatib_list.html", {
        "masjid": masjid, "tanggal": tanggal, "today": today,
        "jadwal": jadwal, "petugas": petugas, "is_today": tanggal == today,
    })


@tenant_required
@permission_required("worship.schedules", require_full=True)
def rawatib_add(request):
    """Kompatibilitas: input rawatib manual dialihkan ke mesin aturan imam."""
    messages.info(request, "Jadwal petugas kini mengikuti Kalender Imam (aturan). Atur di tab Aturan atau kelola badal di tab Hari Ini.")
    return redirect("worship:imam")


@tenant_required
@permission_required("worship.schedules", require_full=True)
def rawatib_edit(request, pk):
    """Kompatibilitas: edit rawatib manual dialihkan ke mesin aturan imam."""
    return redirect("worship:imam")


@tenant_required
@permission_required("worship.report_unavailable")
def availability_list(request):
    masjid = request.masjid
    qs = AvailabilityReport.objects.filter(masjid=masjid).select_related("officer", "pengganti", "ditangani_oleh").order_by("-created_at")
    if request.method == "POST":
        q = request.POST.get("q", "")
        if q:
            qs = qs.filter(Q(officer__nama__icontains=q) | Q(status=q))
    return render(request, "worship/availability_list.html", {"masjid": masjid, "reports": qs})


@tenant_required
@permission_required("worship.report_unavailable")
def availability_create(request):
    masjid = request.masjid
    if request.method == "POST":
        form = AvailabilityForm(request.POST, masjid=masjid)
        if form.is_valid():
            r = form.save(commit=False)
            r.masjid = masjid
            r.created_at = timezone.now()
            r.save()
            target_user = r.officer.user if r.officer and r.officer.user else None
            if target_user is not None:
                notify(target_user, masjid, "Laporan berhalangan", f"Laporan berhalangan dari {r.officer.nama} pada {r.tanggal} {r.waktu}", tipe="berhalangan")
            else:
                notify_platform_admins("Laporan berhalangan", f"{r.officer.nama} melaporkan berhalangan pada {r.tanggal} {r.waktu}", tipe="berhalangan")
            messages.success(request, "Laporan berhalangan disimpan.")
            return redirect("worship:availability_list")
    else:
        form = AvailabilityForm(masjid=masjid)
    return render(request, "worship/availability_form.html", {"masjid": masjid, "form": form})


@tenant_required
@permission_required("worship.availability_manage")
def availability_manage(request, pk):
    masjid = request.masjid
    r = get_object_or_404(AvailabilityReport, pk=pk, masjid=masjid)
    if request.method == "POST":
        status = request.POST.get("status")
        pengganti_id = request.POST.get("pengganti")
        catatan = request.POST.get("catatan", "")
        if status:
            r.status = status
        if pengganti_id:
            r.pengganti = get_object_or_404(OfficerProfile, pk=pengganti_id, masjid=masjid)
        if catatan:
            r.catatan_pengurus = catatan
        if r.status == "diterima" and r.pengganti:
            r.jadwal.status = "pengganti"
            r.jadwal.officer = r.pengganti
            r.jadwal.save()
        r.ditangani_oleh = request.user
        r.save()
        messages.success(request, "Laporan berhalangan ditangani.")
        return redirect("worship:availability_list")
    kategori = "jumat" if r.waktu == "jumat" else "harian"
    officers = OfficerProfile.objects.filter(masjid=masjid, is_active=True, kategori=kategori).order_by("nama")
    return render(request, "worship/availability_manage.html", {"masjid": masjid, "report": r, "officers": officers})


@tenant_required
@permission_required("worship.khutbah")
def khutbah_list(request):
    """Halaman Naskah Khutbah: hanya naskah berstatus terbit, dengan tab kategori (tanpa 'Semua')."""
    from worship import khutbah_blocks as kb

    masjid = request.masjid
    kategori = request.GET.get("kategori", "")
    q = request.GET.get("q", "").strip()
    terbit_qs = Khutbah.objects.filter(masjid=masjid, status="terbit").order_by("-tanggal")
    counts = {k: terbit_qs.filter(kategori=k).count() for k, _ in Khutbah.KATEGORI_CHOICES}
    qs = terbit_qs
    if kategori in counts:
        qs = qs.filter(kategori=kategori)
    else:
        kategori = ""
    if q:
        qs = qs.filter(Q(judul__icontains=q) | Q(penyusun__icontains=q))

    items = []
    for k in qs:
        b = k.blocks
        items.append({
            "obj": k,
            "ar": kb.excerpt_ar(b),
            "id": kb.excerpt_id(b),
            "menit": kb.baca_menit(b),
        })
    return render(request, "worship/khutbah_list.html", {
        "masjid": masjid,
        "items": items,
        "kategori": kategori,
        "tabs": [
            {"key": k, "label": label, "count": counts.get(k, 0), "active": kategori == k}
            for k, label in Khutbah.KATEGORI_CHOICES
        ],
        "total_terbit": terbit_qs.count(),
        "q": q,
    })


@tenant_required
@permission_required("worship.khutbah")
def khutbah_detail(request, pk):
    """Mode baca naskah khutbah (lebar penuh, A-/A+, tema, cetak)."""
    masjid = request.masjid
    k = get_object_or_404(Khutbah, pk=pk, masjid=masjid)
    if k.status != "terbit" and not can_edit(request.user, "worship.khutbah", masjid):
        raise PermissionDenied("Naskah ini belum terbit.")
    sections = kb_sections(k.blocks)
    return render(request, "worship/khutbah_detail.html", {
        "masjid": masjid, "khutbah": k, "blocks": k.blocks, "sections": sections,
    })


def kb_sections(blocks):
    from worship import khutbah_blocks as kb

    return kb.sections(blocks)


@tenant_required
@permission_required("worship.khutbah", require_full=True)
def khutbah_editor_list(request):
    """Halaman Editor: tab Publish dan tab Draf, semuanya dapat disunting editor."""
    from worship import khutbah_blocks as kb

    masjid = request.masjid
    status_tab = request.GET.get("status", "draft")
    if status_tab not in ("terbit", "draft"):
        status_tab = "draft"
    semua = Khutbah.objects.filter(masjid=masjid)
    jumlah = {
        "terbit": semua.filter(status="terbit").count(),
        "draft": semua.filter(status="draft").count(),
    }
    qs = semua.filter(status=status_tab).order_by("-tanggal")
    items = []
    for k in qs:
        b = k.blocks
        items.append({"obj": k, "ar": kb.excerpt_ar(b), "id": kb.excerpt_id(b), "status": k.status})
    return render(request, "worship/khutbah_editor_list.html", {
        "masjid": masjid, "items": items, "status_tab": status_tab, "jumlah": jumlah,
    })


def _baca_blocks(request):
    """Ambil blok dari POST (blocks_json) atau fallback JSON langsung."""
    import json

    raw = request.POST.get("blocks_json") or ""
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return khutbah_blocks.normalize_blocks(data)


@tenant_required
@permission_required("worship.khutbah", require_full=True)
def khutbah_add(request):
    masjid = request.masjid
    if request.method == "POST":
        form = KhutbahForm(request.POST, request.FILES)
        blocks = _baca_blocks(request)
        if form.is_valid():
            k = form.save(commit=False)
            k.masjid = masjid
            k.created_by = request.user
            k.isi_blok = blocks
            k.isi_arab = "\n\n".join(b["text"] for b in blocks if b["t"] == "ar")
            k.isi_indonesia = "\n\n".join(b["text"] for b in blocks if b["t"] == "id")
            k.save()
            if k.status == "terbit":
                messages.success(request, "Naskah diterbitkan dan tampil di Naskah Khutbah.")
                return redirect("worship:khutbah_list")
            messages.success(request, "Draft khutbah baru ditambahkan.")
            return redirect("worship:khutbah_edit", pk=k.pk)
    else:
        form = KhutbahForm()
    return render(request, "worship/khutbah_form.html", {"masjid": masjid, "form": form, "objek": None})


@tenant_required
@permission_required("worship.khutbah", require_full=True)
def khutbah_edit(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(Khutbah, pk=pk, masjid=masjid)
    if request.method == "POST":
        form = KhutbahForm(request.POST, request.FILES, instance=obj)
        blocks = _baca_blocks(request)
        if form.is_valid():
            k = form.save(commit=False)
            k.isi_blok = blocks
            k.isi_arab = "\n\n".join(b["text"] for b in blocks if b["t"] == "ar")
            k.isi_indonesia = "\n\n".join(b["text"] for b in blocks if b["t"] == "id")
            k.save()
            if k.status == "terbit":
                messages.success(request, "Naskah diterbitkan dan tampil di Naskah Khutbah.")
                return redirect("worship:khutbah_list")
            messages.success(request, "Draft khutbah disimpan.")
            return redirect("worship:khutbah_edit", pk=k.pk)
    else:
        form = KhutbahForm(instance=obj)
    return render(request, "worship/khutbah_form.html", {"masjid": masjid, "form": form, "objek": obj, "blocks": obj.blocks})


def _baca_kajian_blocks(request):
    import json

    raw = request.POST.get("blocks_json") or ""
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return khutbah_blocks.normalize_blocks(data)


@tenant_required
@permission_required("worship.kajian")
def kajian_list(request):
    """Halaman Naskah Kajian: hanya naskah terbit, tab kategori (Fiqih, Do'a-Do'a, Lainnya)."""
    masjid = request.masjid
    kategori = request.GET.get("kategori", "")
    q = request.GET.get("q", "").strip()
    terbit_qs = KajianEvent.objects.filter(masjid=masjid, status="terbit").order_by("-mulai")
    counts = {k: terbit_qs.filter(kategori=k).count() for k, _ in KajianEvent.KATEGORI_CHOICES}
    qs = terbit_qs
    if kategori in counts:
        qs = qs.filter(kategori=kategori)
    else:
        kategori = ""
    if q:
        qs = qs.filter(Q(judul__icontains=q) | Q(pemateri__icontains=q))
    return render(request, "worship/kajian_list.html", {
        "masjid": masjid,
        "items": list(qs),
        "kategori": kategori,
        "tabs": [
            {"key": k, "label": label, "count": counts.get(k, 0), "active": kategori == k}
            for k, label in KajianEvent.KATEGORI_CHOICES
        ],
        "total_terbit": terbit_qs.count(),
        "q": q,
    })


@tenant_required
@permission_required("worship.kajian")
def kajian_detail(request, pk):
    """Mode baca naskah kajian (lebar penuh, A-/A+, tema, cetak)."""
    masjid = request.masjid
    k = get_object_or_404(KajianEvent, pk=pk, masjid=masjid)
    if k.status != "terbit" and not can_edit(request.user, "worship.kajian", masjid):
        raise PermissionDenied("Naskah kajian ini belum terbit.")
    blocks = k.blocks
    return render(request, "worship/kajian_detail.html", {
        "masjid": masjid, "kajian": k, "blocks": blocks,
        "sections": khutbah_blocks.sections(blocks),
    })


@tenant_required
@permission_required("worship.kajian", require_full=True)
def kajian_editor_list(request):
    """Halaman Editor Kajian: tab Publish dan Draf; semuanya dapat disunting."""
    masjid = request.masjid
    status_tab = request.GET.get("status", "draft")
    if status_tab not in ("terbit", "draft"):
        status_tab = "draft"
    semua = KajianEvent.objects.filter(masjid=masjid)
    jumlah = {
        "terbit": semua.filter(status="terbit").count(),
        "draft": semua.filter(status="draft").count(),
    }
    qs = semua.filter(status=status_tab).order_by("-mulai")
    return render(request, "worship/kajian_editor_list.html", {
        "masjid": masjid, "items": list(qs), "status_tab": status_tab, "jumlah": jumlah,
    })


@tenant_required
@permission_required("worship.kajian", require_full=True)
def kajian_add(request):
    masjid = request.masjid
    if request.method == "POST":
        form = KajianEditorForm(request.POST)
        blocks = _baca_kajian_blocks(request)
        if form.is_valid():
            k = form.save(commit=False)
            k.masjid = masjid
            k.created_by = request.user
            k.isi_blok = blocks
            k.deskripsi = "\n\n".join(b["text"] for b in blocks if b["t"] == "id")
            k.save()
            if k.status == "terbit":
                messages.success(request, "Naskah diterbitkan dan tampil di Naskah Kajian.")
                return redirect("worship:kajian_list")
            messages.success(request, "Draft kajian baru ditambahkan.")
            return redirect("worship:kajian_edit", pk=k.pk)
    else:
        form = KajianEditorForm()
    return render(request, "worship/kajian_form.html", {"masjid": masjid, "form": form, "objek": None, "blocks": []})


@tenant_required
@permission_required("worship.kajian", require_full=True)
def kajian_edit(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(KajianEvent, pk=pk, masjid=masjid)
    if request.method == "POST":
        form = KajianEditorForm(request.POST, instance=obj)
        blocks = _baca_kajian_blocks(request)
        if form.is_valid():
            k = form.save(commit=False)
            k.isi_blok = blocks
            k.deskripsi = "\n\n".join(b["text"] for b in blocks if b["t"] == "id")
            k.save()
            if k.status == "terbit":
                messages.success(request, "Naskah diterbitkan dan tampil di Naskah Kajian.")
                return redirect("worship:kajian_list")
            messages.success(request, "Draft kajian disimpan.")
            return redirect("worship:kajian_edit", pk=k.pk)
    else:
        form = KajianEditorForm(instance=obj)
    return render(request, "worship/kajian_form.html", {
        "masjid": masjid, "form": form, "objek": obj, "blocks": obj.blocks,
    })



# ---------- Jadwal Imam Rawatib (mesin aturan sesuai spesifikasi_jadwal_imam.md) ----------

def _tgl_param(request, key="tgl"):
    return _parse_date(request.GET.get(key)) or timezone.localdate()


def _imam_ctx(request, tab):
    return {
        "tab": tab,
        "tgl": request.GET.get("tgl", ""),
        "tgl_q": request.GET.get("tgl") or timezone.localdate().isoformat(),
        "pesan": request.GET.get("pesan"),
    }


@tenant_required
@permission_required("worship.schedules")
def imam_dashboard(request):
    masjid = request.masjid
    tab = request.GET.get("tab", "harian")
    today = timezone.localdate()
    tgl = _tgl_param(request)
    cfg = imam_rules.get_config(masjid)

    ctx = {"masjid": masjid, "today": today, "tgl": tgl, "config": cfg,
           "pesan": request.GET.get("pesan"), "galat": request.GET.get("galat")}

    if tab == "kalender":
        bulan_raw = request.GET.get("bulan", "")
        try:
            by, bm = map(int, bulan_raw.split("-"))
            first = date(by, bm, 1)
        except (ValueError, TypeError):
            first = tgl.replace(day=1)
        prev_m = (first.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        next_m = (first.replace(day=28) + timedelta(days=4)).replace(day=1).strftime("%Y-%m")
        rows = imam_rules.jadwal_bulanan(masjid, first.year, first.month, cfg)
        ctx.update({"bulan": first, "prev_bulan": prev_m, "next_bulan": next_m, "bulan_rows": rows})
    elif tab == "jumat":
        jumat = FridaySchedule.objects.filter(masjid=masjid).select_related("imam", "khotib", "muadzin")
        ctx.update({
            "jumat_depan": jumat.filter(tanggal__gte=today).order_by("tanggal").first(),
            "jumat_mendatang": jumat.filter(tanggal__gte=today).order_by("tanggal"),
            "jumat_lalu": jumat.filter(tanggal__lt=today).order_by("-tanggal")[:12],
        })
    elif tab == "pengaturan":
        form = ImamRuleForm(masjid=masjid, config=cfg)
        pekan = []
        for p in range(5):
            pekan.append({
                "roman": imam_rules.PEKAN_ROM[p],
                "parity": "Ganjil" if (p + 1) % 2 == 1 else "Genap",
                "days": [
                    {"hari": imam_rules.HARI[wd][:3], "field": form[f"subuh_{p}_{wd}"]}
                    for wd in range(7)
                ],
            })
        ctx["form"] = form
        ctx["subuh_pekan"] = pekan
    elif tab == "tertib":
        pass
    else:
        tab = "harian"
        rows = imam_rules.baris_harian(masjid, tgl, cfg)
        officers_harian = list(OfficerProfile.objects.filter(masjid=masjid, is_active=True, kategori="harian").order_by("nama"))
        for row in rows:
            row["tombol"] = imam_rules.tombol_card(row, tgl, request.user, masjid, today=today, cfg=cfg)
            imam_utama = row.get("imam")
            row["pengganti"] = [o for o in officers_harian if not (imam_utama and o.pk == imam_utama.pk)]
        ctx.update({
            "rows": rows,
            "pekan": imam_rules.PEKAN_ROM[imam_rules.pekan_ke(tgl) - 1],
            "prev_tgl": tgl - timedelta(days=1),
            "next_tgl": tgl + timedelta(days=1),
            "is_pengurus": request.user.is_platform_admin or (request.membership and request.membership.peran in ("admin_dkm", "pengurus_ibadah")),
            "riwayat": ImamOverrideLog.objects.filter(masjid=masjid).select_related("imam_utama", "imam_badal").order_by("-tanggal", "-updated_at")[:20],
            "hari": imam_rules.HARI,
            "bulan": imam_rules.BULAN,
            "pengurus_wa": next((o.kontak for o in OfficerProfile.objects.filter(masjid=masjid, peran="imam", is_active=True) if o.kontak), ""),
            "kelompok": imam_rules.kelompok_peran(request.user, masjid),
        })
    ctx["tgl_key"] = tgl.isoformat()
    ctx["tab"] = tab
    return render(request, "worship/imam_dashboard.html", ctx)


@tenant_required
@permission_required("worship.schedules", require_full=True)
def imam_pengaturan_simpan(request):
    masjid = request.masjid
    if request.method == "POST":
        cfg = imam_rules.get_config(masjid)
        form = ImamRuleForm(request.POST, masjid=masjid, config=cfg)
        if form.is_valid():
            form.simpan()
            messages.success(request, "Pengaturan aturan imam tersimpan. Jadwal Hari Ini & Kalender langsung mengikuti.")
        else:
            messages.error(request, "Periksa kembali isian pengaturan.")
    return redirect(f"{reverse('worship:imam')}?tab=pengaturan")


@tenant_required
@permission_required("worship.schedules", require_full=True)
def imam_harian_edit(request):
    """Kompatibilitas: form aturan sekarang di tab Pengaturan."""
    return redirect(f"{reverse('worship:imam')}?tab=pengaturan")


@tenant_required
@permission_required("worship.schedules", require_full=True)
def imam_jumat_add(request):
    masjid = request.masjid
    if request.method == "POST":
        form = FridayScheduleForm(request.POST, masjid=masjid)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.masjid = masjid
            obj.created_by = request.user
            obj.save()
            messages.success(request, "Jadwal Jumat disimpan.")
            return redirect(f"{reverse('worship:imam')}?tab=jumat")
    else:
        form = FridayScheduleForm(masjid=masjid)
    return render(request, "worship/imam_jumat_form.html", {"masjid": masjid, "form": form, "action": "Tambah"})


@tenant_required
@permission_required("worship.schedules", require_full=True)
def imam_jumat_edit(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(FridaySchedule, pk=pk, masjid=masjid)
    if request.method == "POST":
        form = FridayScheduleForm(request.POST, instance=obj, masjid=masjid)
        if form.is_valid():
            form.save()
            messages.success(request, "Jadwal Jumat diperbarui.")
            return redirect(f"{reverse('worship:imam')}?tab=jumat")
    else:
        form = FridayScheduleForm(instance=obj, masjid=masjid)
    return render(request, "worship/imam_jumat_form.html", {"masjid": masjid, "form": form, "action": "Ubah", "objek": obj})


@tenant_required
@permission_required("worship.schedules", require_full=True)
def imam_jumat_delete(request, pk):
    masjid = request.masjid
    obj = get_object_or_404(FridaySchedule, pk=pk, masjid=masjid)
    if request.method == "POST":
        obj.delete()
        messages.success(request, "Jadwal Jumat dihapus.")
    return redirect(f"{reverse('worship:imam')}?tab=jumat")


# ---------- Aksi imam per waktu (aturan.md): hadir, badal, ambil alih, pengambilalihan, darurat, batal ----------

def _imam_redirect(request, tgl, msg=None, err=None):
    q = f"?tgl={tgl.isoformat()}"
    if msg:
        q += f"&pesan={msg}"
    if err:
        q += f"&galat={err}"
    return redirect(reverse("worship:imam") + q)


@tenant_required
@permission_required("worship.schedules")
def imam_aksi(request, tanggal, waktu, aksi):
    """Satu pintu aksi card imam; seluruh aturan ditegakkan lewat imam_rules.validasi_aksi."""
    masjid = request.masjid
    d = _parse_date(tanggal)
    waktu_label = _waktu_label(waktu)
    if not d or not waktu_label or request.method != "POST":
        return redirect("worship:imam")
    if aksi == "koreksi":
        return _imam_redirect(request, d, err="Waktu telah ditutup; tidak ada perubahan.")
    ok, pesan, payload = imam_rules.validasi_aksi(request.user, masjid, d, waktu_label, aksi, request.POST)
    if not ok:
        return _imam_redirect(request, d, err=pesan)

    base = imam_rules.imam_bertugas(masjid, d, waktu_label)
    jenis = payload["jenis"]

    if jenis == "hadir":
        imam_rules.konfirmasi_hadir(masjid, d, waktu_label, request.user)
        return _imam_redirect(request, d, msg="Konfirmasi hadir tersimpan.")

    if jenis == "badal":
        ov = imam_rules.ajukan_badal(masjid, d, waktu_label, payload.get("alasan", ""), request.user)[1]
        _notify_badal(masjid, d, waktu_label, ov, base)
        return _imam_redirect(request, d, msg="Pengajuan badal dikirim. Broadcast ke pengelola & imam lain.")

    if jenis == "ambil":
        imam_rules.ambil_alih(masjid, payload["override"], payload["badal"], request.user)
        _notify_ambil(masjid, d, waktu_label, payload["badal"], base)
        return _imam_redirect(request, d, msg="Tugas diambil alih. Nama pada layar utama kini menampilkan pengganti (badal).")

    if jenis == "pengambilalihan":
        imam_rules.catat_pengambilalihan(masjid, d, waktu_label, payload["badal"], request.POST.get("alasan", ""), request.user)
        _notify_ambil(masjid, d, waktu_label, payload["badal"], base)
        return _imam_redirect(request, d, msg="Pengambilalihan dicatat; nama pada layar utama menampilkan pengganti.")

    if jenis == "darurat":
        imam_rules.catat_darurat(masjid, d, waktu_label, payload["badal"], payload.get("alasan", ""), request.user)
        _notify_ambil(masjid, d, waktu_label, payload["badal"], base)
        return _imam_redirect(request, d, msg="Badal darurat dicatat di log bulanan.")

    if jenis == "batal":
        imam_rules.batalkan_override(masjid, d, waktu_label)
        return _imam_redirect(request, d, msg="Status dikembalikan ke terjadwal.")

    return _imam_redirect(request, d, err="Aksi tidak dikenal.")


@tenant_required
@permission_required("worship.schedules")
def imam_hadir(request, tanggal, waktu):
    """Kompatibilitas URL lama -> diteruskan ke imam_aksi."""
    return redirect("worship:imam_aksi", tanggal=tanggal, waktu=waktu, aksi="hadir")


@tenant_required
@permission_required("worship.schedules")
def imam_badal(request, tanggal, waktu):
    """Halaman detail badal (tetap tersedia untuk shorcut / link lama)."""
    masjid = request.masjid
    d = _parse_date(tanggal)
    waktu_label = _waktu_label(waktu)
    if not d or not waktu_label:
        return redirect("worship:imam")
    base = imam_rules.imam_bertugas(masjid, d, waktu_label)
    ov = ImamOverrideLog.objects.filter(masjid=masjid, tanggal=d, waktu=imam_rules.waktu_key(waktu)).select_related("imam_badal").first()
    win, sisa = imam_rules.jendela(masjid, d, waktu_label)
    kelompok = imam_rules.kelompok_peran(request.user, masjid)
    milik = imam_rules.petugas_milik_jadwal(request.user, masjid, waktu_label, d=d)
    bisa = kelompok in ("pengelola", "petugas") and (kelompok == "pengelola" or milik)
    officers = OfficerProfile.objects.filter(masjid=masjid, is_active=True, kategori="harian").exclude(pk=base.get("imam").pk if base.get("imam") else None).order_by("nama")
    pengurus_wa = next((o.kontak for o in OfficerProfile.objects.filter(masjid=masjid, peran="imam", is_active=True) if o.kontak), "")

    if request.method == "POST":
        aksi = request.POST.get("aksi", "badal")
        ok, pesan, payload = imam_rules.validasi_aksi(request.user, masjid, d, waktu_label, aksi, request.POST)
        if not ok:
            return _imam_redirect(request, d, err=pesan)
        jenis = payload["jenis"]
        if jenis == "badal":
            ov = imam_rules.ajukan_badal(masjid, d, waktu_label, payload.get("alasan", ""), request.user)[1]
            _notify_badal(masjid, d, waktu_label, ov, base)
            return _imam_redirect(request, d, msg="Pengajuan badal dikirim. Broadcast ke pengelola & imam lain.")
        if jenis == "ambil":
            imam_rules.ambil_alih(masjid, payload["override"], payload["badal"], request.user)
            _notify_ambil(masjid, d, waktu_label, payload["badal"], base)
            return _imam_redirect(request, d, msg="Tugas diambil alih.")
        if jenis == "pengambilalihan":
            imam_rules.catat_pengambilalihan(masjid, d, waktu_label, payload["badal"], request.POST.get("alasan", ""), request.user)
            _notify_ambil(masjid, d, waktu_label, payload["badal"], base)
            return _imam_redirect(request, d, msg="Pengambilalihan dicatat.")
        if jenis == "darurat":
            imam_rules.catat_darurat(masjid, d, waktu_label, payload["badal"], payload.get("alasan", ""), request.user)
            _notify_ambil(masjid, d, waktu_label, payload["badal"], base)
            return _imam_redirect(request, d, msg="Badal darurat dicatat di log bulanan.")
        if jenis == "batal":
            imam_rules.batalkan_override(masjid, d, waktu_label)
            return _imam_redirect(request, d, msg="Status dikembalikan ke terjadwal.")

    return render(request, "worship/imam_badal.html", {
        "masjid": masjid, "tgl": d, "waktu": waktu, "waktu_label": waktu_label,
        "base": base, "override": ov, "sisa": sisa, "darurat": win == "darurat",
        "win": win, "officers": officers, "pengurus_wa": pengurus_wa,
        "jam": imam_rules.jam_sholat(masjid, d, waktu_label),
        "hari": imam_rules.HARI, "bulan": imam_rules.BULAN,
        "bisa_kelola": bisa, "pengelola": kelompok == "pengelola", "milik": milik,
    })


def _waktu_label(waktu):
    for w in imam_rules.WAKTU:
        if w.lower() == str(waktu).lower():
            return w
    return None


def _notify_badal(masjid, d, waktu, ov, base):
    from notifications.services import notify
    judul = f"Badal {waktu} {d:%d/%m/%Y}"
    isi = f"{base.get('imam').nama if base.get('imam') else '-'} mengajukan badal untuk {waktu} {d:%d/%m/%Y}. Alasan: {ov.alasan}"
    targets = set()
    for m in masjid.anggota.filter(status="aktif", peran__in=["admin_dkm", "pengurus_ibadah"]).select_related("user"):
        if m.user_id:
            targets.add(m.user_id)
    for o in OfficerProfile.objects.filter(masjid=masjid, is_active=True, user__isnull=False).exclude(pk=base.get("imam").pk if base.get("imam") else None):
        targets.add(o.user_id)
    from accounts.models import User
    for u in User.objects.filter(pk__in=targets, is_active=True):
        notify(u, masjid, judul, isi, tipe="berhalangan", link=f"/ibadah/imam/?tgl={d.isoformat()}")


def _notify_ambil(masjid, d, waktu, badal, base):
    from notifications.services import notify
    judul = f"Badal {waktu} {d:%d/%m/%Y} diambil alih"
    isi = f"{badal.nama} mengambil alih tugas {waktu} {d:%d/%m/%Y}."
    for m in masjid.anggota.filter(status="aktif", peran__in=["admin_dkm", "pengurus_ibadah"]).select_related("user"):
        if m.user_id:
            notify(m.user, masjid, judul, isi, tipe="jadwal", link=f"/ibadah/imam/?tgl={d.isoformat()}")
    if base.get("imam") and base["imam"].user:
        notify(base["imam"].user, masjid, judul, isi, tipe="jadwal", link=f"/ibadah/imam/?tgl={d.isoformat()}")
