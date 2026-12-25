"""Mesin aturan Jadwal Imam Rawatib sesuai spesifikasi_jadwal_imam.md.

Urutan prioritas:
1. Jumat Dzuhur        -> jadwal Shalat Jumat (FridaySchedule)
2. Kamis Maghrib/Isya  -> Malam Jumat, pekan ganjil/genap
3. Jadwal tetap        -> Dzuhur, Ashar, Maghrib, Isya
4. Subuh               -> rotasi 2 hari Nazmudin/Masturi per pekan (I-V)

Override per (tanggal, waktu) disimpan di ImamOverrideLog.
"""
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from .models import FridaySchedule, ImamOverrideLog, ImamRuleConfig, OfficerProfile, PrayerTime

WAKTU = ["Subuh", "Dzuhur", "Ashar", "Maghrib", "Isya"]
WAKTU_KEY = {w: w.lower() for w in WAKTU}
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
PEKAN_ROM = ["I", "II", "III", "IV", "V"]
DEFAULT_JAM = {"Subuh": "04:30", "Dzuhur": "12:05", "Ashar": "15:15", "Maghrib": "18:05", "Isya": "19:15"}
BADAL_MIN_MENIT = 60
KONFIRMASI_WINDOW = 20
HADIR_TUTUP_SEBELUM_AZAN = 15


def _prev_waktu(d, waktu):
    """Waktu sholat sebelumnya (untuk jendela komitmen hadir)."""
    idx = WAKTU.index(waktu)
    if idx == 0:
        return d - timedelta(days=1), WAKTU[-1]
    return d, WAKTU[idx - 1]


def jendela_hadir(masjid, d, waktu, now=None):
    """Jendela 'Tandai Hadir' (komitmen petugas untuk sholat yang akan datang).

    Dibuka setelah sholat sebelumnya selesai + 20 menit, ditutup H-15 menit
    sebelum azan sholat itu. Kembalikan dict:
      terbuka      : bool
      buka         : datetime
      tutup        : datetime
      buka_jam     : str 'HH:MM'
      tutup_jam    : str 'HH:MM'
      sebelumnya   : label waktu sebelumnya (mis. 'Isya')
      belum_buka   : bool
    """
    now = now or timezone.localtime()
    prev_d, prev_w = _prev_waktu(d, waktu)
    prev_jam = jam_sholat(masjid, prev_d, prev_w)
    buka = timezone.make_aware(datetime.combine(prev_d, prev_jam)) + timedelta(minutes=KONFIRMASI_WINDOW)
    target = timezone.make_aware(datetime.combine(d, jam_sholat(masjid, d, waktu)))
    tutup = target - timedelta(minutes=HADIR_TUTUP_SEBELUM_AZAN)
    return {
        "terbuka": buka <= now < tutup,
        "buka": buka,
        "tutup": tutup,
        "buka_jam": buka.strftime("%H:%M"),
        "tutup_jam": tutup.strftime("%H:%M"),
        "sebelumnya": prev_w,
        "belum_buka": now < buka,
    }


def pekan_ke(d):
    return (d.day + 6) // 7


def kosongkan_pola():
    return [[None for _ in range(7)] for _ in range(5)]


def default_config(masjid):
    """Konfigurasi awal (pola Subuh sesuai tabel spesifikasi 2.2) untuk masjid yang belum punya aturan."""
    officers = list(OfficerProfile.objects.filter(masjid=masjid, is_active=True, kategori="harian").order_by("nama"))
    by_role = {}
    for o in officers:
        by_role.setdefault(o.peran, o)
    imam = [o for o in officers if o.peran == "imam"]
    ahmad = next((o for o in imam if "ahmad" in o.nama.lower()), imam[0] if imam else None)
    masturi = next((o for o in imam if "masturi" in o.nama.lower()), imam[1] if len(imam) > 1 else ahmad)
    nazmudin = next((o for o in imam if "nazmudin" in o.nama.lower()), imam[2] if len(imam) > 2 else masturi)
    deni = next((o for o in imam if "deni" in o.nama.lower()), None)
    fathur = next((o for o in imam if "fathur" in o.nama.lower() or "fathurohman" in o.nama.lower()), None)
    holil = next((o for o in imam if "holil" in o.nama.lower()), None)
    tetap = {
        "Dzuhur": ahmad.pk if ahmad else None,
        "Ashar": (deni or ahmad).pk if (deni or ahmad) else None,
        "Maghrib": (fathur or ahmad).pk if (fathur or ahmad) else None,
        "Isya": (holil or ahmad).pk if (holil or ahmad) else None,
    }
    pola = []
    for p in range(5):
        row = []
        for wd in range(7):
            if p == 4:
                row.append(nazmudin.pk if wd < 4 and nazmudin else None)
            elif (p + wd) % 2 == 0:
                row.append(nazmudin.pk if nazmudin else None)
            else:
                row.append(masturi.pk if masturi else None)
        pola.append(row)
    return {
        "tetap": tetap,
        "malam_jumat": {
            "ganjil": ahmad.pk if ahmad else None,
            "genap": masturi.pk if masturi else None,
        },
        "subuh_pola": pola,
    }


def get_config(masjid):
    cfg, _ = ImamRuleConfig.objects.get_or_create(masjid=masjid, defaults=default_config(masjid))
    return cfg


def _officer(masjid, pk):
    """Petugas imam AKTIF sesuai aturan; petugas nonaktif tidak dipakai."""
    if not pk:
        return None
    try:
        return OfficerProfile.objects.filter(masjid=masjid, pk=int(pk), is_active=True).first()
    except (TypeError, ValueError):
        return None


def _officer_nonaktif(masjid, pk):
    """Bila pk menunjuk petugas yang ada tapi nonaktif, kembalikan objeknya (untuk pesan UI)."""
    if not pk:
        return None
    try:
        return OfficerProfile.objects.filter(masjid=masjid, pk=int(pk), is_active=False).first()
    except (TypeError, ValueError):
        return None


def _imam_jumat(masjid, d):
    js = FridaySchedule.objects.filter(masjid=masjid, tanggal=d).select_related("imam", "khotib", "muadzin").first()
    if not js:
        return {"imam": None, "khotib": None, "muadzin": None, "jumat": None, "sumber": "jumat", "label": "Shalat Jumat", "nonaktif": []}
    nonaktif = []
    for label, obj in (("Imam", js.imam), ("Khotib", js.khotib), ("Muadzin", js.muadzin)):
        if obj and not obj.is_active:
            nonaktif.append(label + " " + obj.nama)
    return {"imam": js.imam, "khotib": js.khotib, "muadzin": js.muadzin, "jumat": js, "sumber": "jumat", "label": "Shalat Jumat", "nonaktif": nonaktif}


def _imam_nonaktif_label(masjid, pk):
    obj = _officer_nonaktif(masjid, pk)
    return obj.nama if obj else ""


def imam_bertugas(masjid, d, waktu, cfg=None):
    """Imam untuk (tanggal, waktu) berdasarkan aturan; tanpa override."""
    cfg = cfg or get_config(masjid)
    wd = d.weekday()
    if wd == 4 and waktu == "Dzuhur":
        return _imam_jumat(masjid, d)
    if wd == 3 and waktu in ("Maghrib", "Isya"):
        ganjil = pekan_ke(d) % 2 == 1
        key = "ganjil" if ganjil else "genap"
        pk = (cfg.malam_jumat or {}).get(key)
        return {
            "imam": _officer(masjid, pk),
            "nonaktif": _imam_nonaktif_label(masjid, pk),
            "sumber": "malam_jumat",
            "label": "Malam Jumat · pekan " + ("ganjil" if ganjil else "genap"),
        }
    if waktu == "Subuh":
        pola = cfg.subuh_pola or kosongkan_pola()
        pk = None
        try:
            pk = pola[pekan_ke(d) - 1][wd]
        except (IndexError, TypeError):
            pk = None
        return {"imam": _officer(masjid, pk), "nonaktif": _imam_nonaktif_label(masjid, pk), "sumber": "subuh", "label": "Rotasi Subuh · Pekan " + PEKAN_ROM[pekan_ke(d) - 1]}
    pk = (cfg.tetap or {}).get(waktu)
    return {"imam": _officer(masjid, pk), "nonaktif": _imam_nonaktif_label(masjid, pk), "sumber": "tetap", "label": "Jadwal tetap"}


def jam_sholat(masjid, d, waktu):
    """Waktu sholat dari PrayerTime masjid bila ada, fallback default."""
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=d).first()
    if jadwal:
        val = getattr(jadwal, waktu.lower(), None)
        if val:
            return val
    hh, mm = DEFAULT_JAM[waktu].split(":")
    return time(int(hh), int(mm))


def baris_harian(masjid, d, cfg=None, with_override=True):
    cfg = cfg or get_config(masjid)
    overrides = {}
    if with_override:
        for ov in ImamOverrideLog.objects.filter(masjid=masjid, tanggal=d).select_related("imam_badal"):
            overrides[ov.waktu] = ov
    rows = []
    for w in WAKTU:
        base = imam_bertugas(masjid, d, w, cfg)
        ov = overrides.get(WAKTU_KEY[w])
        rows.append({
            **base,
            "waktu": w,
            "jam": jam_sholat(masjid, d, w),
            "override": ov,
            "status": ov.status if ov else "terjadwal",
            "imam_tampil": (ov.imam_badal if ov and ov.status in ("digantikan", "darurat") and ov.imam_badal else base.get("imam")),
        })
    return rows


def sisa_menit(masjid, d, waktu, now=None):
    now = now or timezone.localtime()
    jam = jam_sholat(masjid, d, waktu)
    target = timezone.make_aware(datetime.combine(d, jam))
    return int((target - now).total_seconds() // 60)


def ajukan_badal(masjid, d, waktu, alasan, user=None):
    """Kembalikan (ok, override_or_None, sisa). Gagal bila sisa < 60 menit."""
    sisa = sisa_menit(masjid, d, waktu)
    if sisa < BADAL_MIN_MENIT:
        return False, None, sisa
    base = imam_bertugas(masjid, d, waktu)
    ov, _ = ImamOverrideLog.objects.update_or_create(
        masjid=masjid, tanggal=d, waktu=waktu_key(waktu),
        defaults={
            "imam_utama": base.get("imam"),
            "imam_badal": None,
            "status": "menunggu_badal",
            "alasan": alasan.strip(),
            "waktu_lapor": timezone.now(),
            "dilaporkan_oleh": user if getattr(user, "is_authenticated", False) else None,
        },
    )
    return True, ov, sisa


def ambil_alih(masjid, ov, badal, user=None):
    ov.imam_badal = badal
    ov.status = "digantikan"
    ov.dicatat_oleh = user if getattr(user, "is_authenticated", False) else None
    if not ov.alasan:
        ov.alasan = "Diambil alih"
    ov.save()
    return ov


def catat_darurat(masjid, d, waktu, badal, alasan, user=None):
    base = imam_bertugas(masjid, d, waktu)
    ov, _ = ImamOverrideLog.objects.update_or_create(
        masjid=masjid, tanggal=d, waktu=waktu_key(waktu),
        defaults={
            "imam_utama": base.get("imam"),
            "imam_badal": badal,
            "status": "darurat",
            "alasan": alasan.strip() or "Imam belum hadir saat iqamah",
            "waktu_lapor": timezone.now(),
            "dicatat_oleh": user if getattr(user, "is_authenticated", False) else None,
        },
    )
    return ov


def konfirmasi_hadir(masjid, d, waktu, user=None):
    base = imam_bertugas(masjid, d, waktu)
    ov, _ = ImamOverrideLog.objects.update_or_create(
        masjid=masjid, tanggal=d, waktu=waktu_key(waktu),
        defaults={
            "imam_utama": base.get("imam"),
            "imam_badal": None,
            "status": "hadir",
            "alasan": "",
            "waktu_lapor": timezone.now(),
            "dilaporkan_oleh": user if getattr(user, "is_authenticated", False) else None,
        },
    )
    return ov


def waktu_key(waktu):
    """Normalisasi label atau key menjadi key kecil (mis. 'Dzuhur' atau 'dzuhur' -> 'dzuhur')."""
    val = str(waktu or "").strip().lower()
    return WAKTU_KEY.get(val, val)


def batalkan_override(masjid, d, waktu):
    return ImamOverrideLog.objects.filter(masjid=masjid, tanggal=d, waktu=waktu_key(waktu)).delete()


def jadwal_bulanan(masjid, tahun, bulan, cfg=None):
    """Matriks tanggal 1..n untuk kalender bulanan; override dipetakan per (tanggal, waktu)."""
    import calendar

    cfg = cfg or get_config(masjid)
    days = calendar.monthrange(tahun, bulan)[1]
    first = date(tahun, bulan, 1)
    overrides = {
        (ov.tanggal, ov.waktu): ov
        for ov in ImamOverrideLog.objects.filter(masjid=masjid, tanggal__year=tahun, tanggal__month=bulan).select_related("imam_badal")
    }
    rows = []
    for day in range(1, days + 1):
        d = date(tahun, bulan, day)
        cells = []
        for w in WAKTU:
            base = imam_bertugas(masjid, d, w, cfg)
            ov = overrides.get((d, WAKTU_KEY[w]))
            cells.append({**base, "override": ov, "waktu": w})
        rows.append({"tanggal": d, "pekan": pekan_ke(d), "pekan_rom": PEKAN_ROM[pekan_ke(d) - 1], "is_jumat": d.weekday() == 4, "cells": cells})
    return rows


# ---------------------------------------------------------------------------
# Aturan alur aksi card imam (lihat aturan.md)
# ---------------------------------------------------------------------------

PERAN_PENGELOLA = (
    "platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm",
    "ketua_agama", "pengurus_ibadah",
)
STATUS_VALID = ("terjadwal", "hadir", "menunggu_badal", "digantikan", "darurat")


def jendela(masjid, d, waktu, now=None):
    """Tentukan jendela waktu untuk (tanggal, waktu).

    return (nama, sisa_menit):
      normal  -> sebelum azan, sisa >= 60 menit (badal normal)
      darurat -> sisa < 60 menit s.d. 20 menit setelah azan (pengelola menunjuk badal)
      ditutup -> lebih dari 20 menit setelah azan
    """
    now = now or timezone.localtime()
    jam = jam_sholat(masjid, d, waktu)
    target = timezone.make_aware(datetime.combine(d, jam))
    sisa = int((target - now).total_seconds() // 60)
    if sisa >= BADAL_MIN_MENIT:
        return "normal", sisa
    if sisa >= -KONFIRMASI_WINDOW:
        return "darurat", sisa
    return "ditutup", sisa


def peran_user(user, masjid):
    """Peran efektif pengguna pada masjid: platform_admin / admin_dkm / pengurus_ibadah / petugas_ibadah / sekretaris / lain."""
    if not getattr(user, "is_authenticated", False):
        return None
    if getattr(user, "is_platform_admin", False):
        return "platform_admin"
    membership = user.memberships.filter(masjid=masjid, status="aktif").first()
    return membership.peran if membership else None


def kelompok_peran(user, masjid):
    """Kembalikan 'pengelola', 'petugas', 'sekretaris', atau None."""
    peran = peran_user(user, masjid)
    if peran in PERAN_PENGELOLA:
        return "pengelola"
    if peran == "petugas_ibadah":
        return "petugas"
    if peran == "sekretaris":
        return "sekretaris"
    return None


def _petugas_ids_for_user(user, masjid):
    return set(OfficerProfile.objects.filter(masjid=masjid, user=user, is_active=True).values_list("pk", flat=True))


def petugas_milik_jadwal(user, masjid, waktu, d=None, cfg=None):
    """Apakah pengguna adalah Petugas yang memiliki jadwal imam pada waktu tersebut.

    Dicocokkan lewat OfficerProfile.user (petugas aktif kategori harian). Bila
    d dan cfg diberikan, imam utama pada tanggal itu harus salah satu milik pengguna.
    """
    ids = _petugas_ids_for_user(user, masjid)
    if not ids:
        return False
    if d is not None and cfg is not None:
        base = imam_bertugas(masjid, d, waktu, cfg)
        imam = base.get("imam")
        return bool(imam and imam.pk in ids)
    return True


def boleh_kelola_card(user, masjid, waktu, d=None, cfg=None):
    """Pengelola -> semua card. Petugas -> hanya card miliknya. Sekretaris/lain -> tidak."""
    kelompok = kelompok_peran(user, masjid)
    if kelompok == "pengelola":
        return True
    if kelompok == "petugas":
        return petugas_milik_jadwal(user, masjid, waktu, d=d, cfg=cfg)
    return False


def tombol_card(row, d, user, masjid, today=None, cfg=None):
    """Bangun daftar tombol untuk satu baris card sesuai aturan.md (revisi alur Tandai Hadir).

    Mengembalikan dict:
      boleh, pengelola, milik, jendela, sisa,
      hadir_terbuka, hadir_buka_jam, hadir_tutup_jam, hadir_prev,
      aksi: list dict {label, nama, cls, aktif, alasan, konfirmasi, pilihan, form_extra, icon, url}
      keterangan, is_jumat
    """
    today = today or timezone.localdate()
    waktu = row["waktu"]
    status = row.get("status", "terjadwal")
    now = timezone.localtime()
    win, sisa = jendela(masjid, d, waktu, now=now)
    hd = jendela_hadir(masjid, d, waktu, now=now)
    kelompok = kelompok_peran(user, masjid)
    pengelola = kelompok == "pengelola"
    milik = petugas_milik_jadwal(user, masjid, waktu, d=d, cfg=cfg)
    boleh = pengelola or milik
    kemarin = d < today
    besok = d > today

    hasil = {
        "boleh": boleh, "pengelola": pengelola, "milik": milik,
        "jendela": win, "sisa": sisa,
        "hadir_terbuka": hd["terbuka"], "hadir_buka_jam": hd["buka_jam"],
        "hadir_tutup_jam": hd["tutup_jam"], "hadir_prev": hd["sebelumnya"],
        "aksi": [], "keterangan": None,
        "is_jumat": bool(d.weekday() == 4 and waktu == "Dzuhur"),
    }

    # Dzuhur hari Jumat -> ringkasan Shalat Jumat (digambar khusus di template)
    if hasil["is_jumat"]:
        return hasil

    if kelompok is None or kelompok == "sekretaris":
        hasil["keterangan"] = "Hanya dapat dilihat"
        return hasil

    if not boleh:
        hasil["keterangan"] = "Hanya dapat dilihat"
        return hasil

    def aksi(label, nama, cls, *, aktif=True, alasan=None, konfirmasi=False, pilihan=False, form_extra=None, icon="", url=None):
        hasil["aksi"].append({
            "label": label, "nama": nama, "cls": cls, "aktif": aktif, "alasan": alasan,
            "konfirmasi": konfirmasi, "pilihan": pilihan, "form_extra": form_extra,
            "icon": icon, "url": url,
        })

    # Alasan tombol Tandai Hadir nonaktif
    if hd["belum_buka"]:
        alasan_hadir = f"Dibuka pukul {hd['buka_jam']} setelah sholat {hd['sebelumnya']} selesai"
    else:
        alasan_hadir = f"Ditutup pukul {hd['tutup_jam']} (H-15 menit sebelum azan)"

    # Tanggal lampau
    if kemarin:
        if kelompok != "pengelola":
            hasil["aksi"] = []
            hasil["keterangan"] = "Tanggal lampau hanya dapat dikoreksi pengelola"
            return hasil
        if status == "menunggu_badal":
            aksi("Ambil Alih Tugas", "ambil", "btn-imam", pilihan=True, icon="fa-people-arrows")
            aksi("Batalkan pengajuan", "batal", "btn-imam-soft", konfirmasi=True)
        elif status in ("digantikan", "darurat", "hadir"):
            aksi("Kembalikan ke terjadwal", "batal", "btn-imam-soft", konfirmasi=True)
        elif status == "terjadwal":
            aksi("Catat Badal Darurat", "darurat", "btn-imam-danger", pilihan=True, form_extra="alasan", icon="fa-triangle-exclamation")
        return hasil

    # Tanggal mendatang (besok dan seterusnya): hanya Ajukan Badal / batalkan pengajuan
    if besok:
        if status == "terjadwal":
            aksi("Ajukan Badal", "badal", "btn-imam", form_extra="alasan", icon="fa-user-clock", url="badal")
        elif status == "menunggu_badal":
            aksi("Batalkan pengajuan", "batal", "btn-imam-soft", konfirmasi=True)
        elif status in ("digantikan", "darurat", "hadir"):
            if pengelola:
                aksi("Kembalikan ke terjadwal", "batal", "btn-imam-soft", konfirmasi=True)
        return hasil

    # Hari ini
    if status == "terjadwal":
        # Tandai Hadir: komitmen petugas, dibuka setelah sholat sebelumnya selesai +20mnt s.d. H-15 azan
        if hd["terbuka"]:
            aksi("Tandai Hadir", "hadir", "btn-imam", icon="fa-check")
        else:
            aksi("Tandai Hadir", "hadir", "btn-imam-ghost", aktif=False, alasan=alasan_hadir)

        if win == "normal":
            aksi("Ajukan Badal", "badal", "btn-imam-soft", form_extra="alasan", icon="fa-user-clock", url="badal")
        elif win == "darurat":
            if pengelola:
                aksi("Catat Badal Darurat", "darurat", "btn-imam-danger", pilihan=True, form_extra="alasan", icon="fa-triangle-exclamation")
            else:
                aksi("Ajukan Badal Darurat", "darurat_wa", "btn-imam-danger", url="wa")
        else:
            aksi("Koreksi (Pengelola)" if pengelola else "Ditutup", "koreksi", "btn-imam-ghost",
                 aktif=False, alasan="Waktu telah ditutup." if pengelola else "Waktu sholat telah ditutup")
    elif status == "hadir":
        if win == "darurat" and pengelola:
            aksi("Catat Badal Darurat", "darurat", "btn-imam-danger", pilihan=True, form_extra="alasan", icon="fa-triangle-exclamation")
        elif win == "normal":
            aksi("Ajukan Badal", "badal", "btn-imam-soft", form_extra="alasan", icon="fa-user-clock", url="badal")
        if win == "ditutup" and not pengelola:
            hasil["keterangan"] = "Waktu sholat telah ditutup"
        else:
            aksi("Batalkan kehadiran", "batal", "btn-imam-soft", konfirmasi=True)
    elif status == "menunggu_badal":
        if pengelola:
            aksi("Ambil Alih Tugas", "ambil", "btn-imam", pilihan=True, icon="fa-people-arrows")
        aksi("Batalkan pengajuan", "batal", "btn-imam-soft", konfirmasi=True)
        if pengelola and win in ("darurat", "ditutup"):
            aksi("Catat Badal Darurat", "darurat", "btn-imam-danger", pilihan=True, form_extra="alasan")
    elif status in ("digantikan", "darurat"):
        if pengelola:
            aksi("Kembalikan ke terjadwal", "batal", "btn-imam-soft", konfirmasi=True)

    if win == "ditutup" and status in ("terjadwal", "hadir") and not pengelola:
        hasil["keterangan"] = "Waktu sholat telah ditutup"
    return hasil


def _officer_pengganti(masjid, form, imam_utama):
    badal_id = (form.get("badal") or "").strip()
    if not badal_id:
        return None, "Pilih pengganti terlebih dahulu."
    badal = OfficerProfile.objects.filter(pk=badal_id, masjid=masjid, is_active=True, kategori="harian").first()
    if not badal:
        return None, "Pengganti tidak valid atau tidak aktif."
    if imam_utama and badal.pk == imam_utama.pk:
        return None, "Pengganti tidak boleh sama dengan imam utama."
    return badal, None


def validasi_aksi(user, masjid, d, waktu, aksi, form, sekarang=None):
    """Validasi transisi aksi mengikuti aturan.md.

    Kembalikan (ok: bool, pesan: str|None, payload: dict).
    Jika ok True, payload berisi data untuk view (jenis, badal, alasan, override).
    """
    sekarang = sekarang or timezone.localtime()
    today = timezone.localdate(sekarang)
    kelompok = kelompok_peran(user, masjid)
    cfg = get_config(masjid)
    win, sisa = jendela(masjid, d, waktu, now=sekarang)
    ov = ImamOverrideLog.objects.filter(masjid=masjid, tanggal=d, waktu=waktu_key(waktu)).select_related("imam_badal").first()
    status = ov.status if ov else "terjadwal"
    base = imam_bertugas(masjid, d, waktu, cfg)
    imam_utama = base.get("imam")

    if kelompok is None or kelompok == "sekretaris":
        return False, "Peran Anda tidak memiliki hak aksi.", {}
    if d.weekday() == 4 and waktu_key(waktu) == "dzuhur":
        return False, "Dzuhur hari Jumat dikelola lewat jadwal Shalat Jumat.", {}
    if kelompok == "petugas" and not pemilik_jadwal(user, masjid, imam_utama):
        return False, "Anda bukan pemilik jadwal ini.", {}
    if d < today and kelompok != "pengelola":
        return False, "Tanggal lampau hanya dapat dikoreksi pengelola.", {}
    if d > today and aksi in ("hadir", "ambil", "darurat", "pengambilalihan"):
        return False, "Aksi ini hanya berlaku untuk hari ini.", {}

    if aksi == "hadir":
        if d != today:
            return False, "Tandai hadir hanya untuk hari ini.", {}
        hd = jendela_hadir(masjid, d, waktu, now=sekarang)
        if not hd["terbuka"]:
            if hd["belum_buka"]:
                return False, f"Tandai hadir dibuka pukul {hd['buka_jam']} setelah sholat {hd['sebelumnya']} selesai.", {}
            return False, f"Tandai hadir ditutup pukul {hd['tutup_jam']} (H-15 menit sebelum azan).", {}
        if status != "terjadwal":
            return False, f"Status saat ini ({status}) tidak dapat ditandai hadir.", {}
        return True, None, {"jenis": "hadir", "imam_utama": imam_utama}

    if aksi == "badal":
        if d <= today and win != "normal":
            if win == "darurat":
                return False, f"Sisa waktu {sisa} menit (<60). Gunakan jalur darurat: hubungi pengurus / catat badal darurat.", {}
            return False, "Waktu badal sudah lewat.", {}
        if status not in ("terjadwal", "hadir"):
            return False, f"Status saat ini ({status}) tidak dapat diajukan badal.", {}
        alasan = (form.get("alasan") or "").strip() or "Tanpa alasan"
        return True, None, {"jenis": "badal", "alasan": alasan, "imam_utama": imam_utama}

    if aksi == "ambil":
        if kelompok != "pengelola":
            return False, "Hanya pengelola yang dapat mengambil alih.", {}
        if status != "menunggu_badal":
            return False, f"Tidak ada pengajuan badal untuk diambil alih (status: {status}).", {}
        badal, err = _officer_pengganti(masjid, form, imam_utama)
        if err:
            return False, err, {}
        return True, None, {"jenis": "ambil", "badal": badal, "override": ov, "imam_utama": imam_utama}

    if aksi == "pengambilalihan":
        if kelompok != "pengelola":
            return False, "Hanya pengelola yang dapat menunjuk badal.", {}
        if d != today:
            return False, "Penunjukan badal hanya untuk hari ini.", {}
        if win != "darurat":
            return False, "Penunjukan badal hanya dalam kondisi darurat (kurang dari 60 menit sebelum azan).", {}
        if status not in ("terjadwal", "hadir", "menunggu_badal"):
            return False, f"Status saat ini ({status}) tidak dapat dialihkan.", {}
        badal, err = _officer_pengganti(masjid, form, imam_utama)
        if err:
            return False, err, {}
        return True, None, {"jenis": "pengambilalihan", "badal": badal, "override": ov, "imam_utama": imam_utama}

    if aksi == "darurat":
        if kelompok != "pengelola":
            return False, "Hanya pengelola yang dapat menunjuk badal darurat.", {}
        if d > today:
            return False, "Badal darurat hanya untuk hari ini atau koreksi tanggal lampau.", {}
        if d == today and win != "darurat":
            return False, "Badal darurat hanya dalam kondisi darurat (kurang dari 60 menit sebelum azan).", {}
        badal, err = _officer_pengganti(masjid, form, imam_utama)
        if err:
            return False, err, {}
        alasan = (form.get("alasan") or "").strip()
        return True, None, {"jenis": "darurat", "badal": badal, "alasan": alasan, "override": ov, "imam_utama": imam_utama}

    if aksi == "batal":
        if status not in ("hadir", "menunggu_badal", "digantikan", "darurat"):
            return False, "Tidak ada status yang dapat dibatalkan.", {}
        if d == today and win == "ditutup" and kelompok != "pengelola":
            return False, "Waktu sholat telah ditutup.", {}
        return True, None, {"jenis": "batal", "override": ov, "status_lama": status}
    return False, "Aksi tidak dikenal.", {}


def pemilik_jadwal(user, masjid, imam_utama):
    """Apakah pengguna adalah pemilik OfficerProfile imam utama (lewat FK user)."""
    if not imam_utama or not imam_utama.user_id:
        return False
    return int(imam_utama.user_id) == int(user.pk)


def catat_pengambilalihan(masjid, d, waktu, badal, alasan="", user=None):
    base = imam_bertugas(masjid, d, waktu)
    ov, _ = ImamOverrideLog.objects.update_or_create(
        masjid=masjid, tanggal=d, waktu=waktu_key(waktu),
        defaults={
            "imam_utama": base.get("imam"),
            "imam_badal": badal,
            "status": "digantikan",
            "alasan": alasan.strip() or "Diambil alih",
            "waktu_lapor": timezone.now(),
            "dicatat_oleh": user if getattr(user, "is_authenticated", False) else None,
        },
    )
    return ov
