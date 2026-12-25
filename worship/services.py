import math

from django.core.cache import cache
from django.utils import timezone

from worship.models import PrayerTime

CACHE_TTL_SECONDS = 60 * 60 * 24

HIJRI_MONTHS = [
    "Muharram", "Safar", "Rabiul Awal", "Rabiul Akhir", "Jumadil Awal", "Jumadil Akhir",
    "Rajab", "Sya'ban", "Ramadhan", "Syawal", "Dzulqa'dah", "Dzulhijjah",
]


def _hijri_tabular(d):
    """Perkiraan tanggal Hijriah dari kalender Masehi (metode tabular Kuwaiti)."""
    day, month, year = d.day, d.month, d.year
    if month < 3:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    jd = int(365.25 * (year + 4716)) + int(30.6001 * (month + 1)) + day + b - 1524
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    h_month = (24 * l) // 709
    h_day = l - (709 * h_month) // 24
    h_year = 30 * n + j - 30
    month_name = HIJRI_MONTHS[max(0, min(11, h_month - 1))]
    return {"hari": h_day, "bulan": month_name, "tahun": h_year, "teks": f"{h_day} {month_name} {h_year} H", "sumber": "lokal"}


def _tz_offset(masjid=None):
    """Offset jam dari zona waktu masjid (default WIB = 7)."""
    zona = getattr(masjid, "zona_waktu", "") or "Asia/Jakarta"
    return {"Asia/Jakarta": 7.0, "Asia/Pontianak": 7.0,
            "Asia/Makassar": 8.0, "Asia/Jayapura": 9.0}.get(zona, 7.0)


def hijri_date(d, masjid=None):
    """Tanggal Hijriah via hisab Skyfield (falak), fallback tabular lokal."""
    key = f"hijri:falak:{d.isoformat()}"
    cached = cache.get(key)
    if cached:
        return cached

    try:
        from astronomy import falak_client as falak
        if falak.is_configured():
            lat = float(getattr(masjid, "lat", None) or -6.8048)
            lon = float(getattr(masjid, "lng", None) or 110.8405)
            dt = f"{d.isoformat()} 12:00:00"
            res = falak.hijriah(dt, lat=lat, lon=lon, elev=0, tz_offset=_tz_offset(masjid))
            if res and res.get("hijriah"):
                h = res["hijriah"]
                result = {
                    "hari": h["tanggal"], "bulan": h["bulan_nama"], "tahun": h["tahun"],
                    "teks": h["format"], "sumber": "falak",
                }
                cache.set(key, result, CACHE_TTL_SECONDS)
                return result
    except Exception:
        pass

    result = _hijri_tabular(d)
    cache.set(key, result, 600)
    return result


def qibla_direction(lat, lng):
    """Arah kiblat relatif terhadap utara (derajat) menuju Ka'bah (21.4225, 39.8262)."""
    kaaba_lat = math.radians(21.4225)
    kaaba_lng = math.radians(39.8262)
    lat = math.radians(float(lat))
    lng = math.radians(float(lng))
    delta_lng = kaaba_lng - lng
    x = math.sin(delta_lng) * math.cos(kaaba_lat)
    y = math.cos(lat) * math.sin(kaaba_lat) - math.sin(lat) * math.cos(kaaba_lat) * math.cos(delta_lng)
    bearing = math.degrees(math.atan2(x, y))
    return (bearing + 360) % 360


def hijri_months():
    """Daftar 12 nama bulan Hijriah."""
    return HIJRI_MONTHS


def _approx_dhuha(sunrise):
    """Perkiraan Dhuha: 23 menit setelah terbit."""
    if not sunrise:
        return None
    try:
        hh, mm = sunrise.split(":")[:2]
        total = int(hh) * 60 + int(mm) + 23
        return f"{(total // 60) % 24:02d}:{total % 60:02d}"
    except Exception:
        return None


def _imsak_from_subuh(subuh):
    """Perkiraan Imsak: 10 menit sebelum Subuh."""
    if not subuh:
        return None
    try:
        hh, mm = subuh.split(":")[:2]
        total = int(hh) * 60 + int(mm) - 10
        if total < 0:
            total += 24 * 60
        return f"{total // 60:02d}:{total % 60:02d}"
    except Exception:
        return None


def fetch_prayer_times(lat, lng, date_str, tz_offset=7.0, masjid=None):
    """Ambil jadwal sholat dari hisab Skyfield (falak).

    Mengembalikan dict kompatibel format lama (Imsak/Fajr/Sunrise/Dhuha/Dhuhr/Asr/
    Maghrib/Isha) berisi string 'HH:MM'. Raise bila falak tidak tersedia.
    """
    from astronomy import falak_client as falak

    if not falak.is_configured():
        raise RuntimeError("Layanan falak belum dikonfigurasi")

    setting = None
    try:
        from astronomy.models import AstronomySetting
        if masjid is not None:
            setting = AstronomySetting.objects.filter(masjid=masjid).first()
    except Exception:
        setting = None

    subuh_angle = float(setting.subuh_angle) if setting else -20.0
    isya_angle = float(setting.isya_angle) if setting else -18.0
    ihtiyati = int(setting.ihtiyati_menit) if setting else 2

    res = falak.sholat(
        date_str, lat=lat, lon=lng, elev=0, tz_offset=tz_offset,
        subuh_angle=subuh_angle, isya_angle=isya_angle, ihtiyati_min=ihtiyati,
    )
    if not res or not res.get("jadwal"):
        raise RuntimeError("Data sholat falak kosong")

    jd = res["jadwal"]
    def w(k):
        v = jd.get(k) or {}
        return v.get("waktu")

    subuh = w("subuh")
    terbit = w("terbit")
    return {
        "Imsak": _imsak_from_subuh(subuh),
        "Fajr": subuh,
        "Sunrise": terbit,
        "Dhuha": _approx_dhuha(terbit),
        "Dhuhr": w("dzuhur"),
        "Asr": w("ashar"),
        "Maghrib": w("maghrib"),
        "Isha": w("isya"),
    }


def _parse_jam(value):
    """Ubah string jam ('04:40' / '04:40 (+07)') menjadi datetime.time."""
    from datetime import time as dtime

    if value is None:
        return None
    if isinstance(value, dtime):
        return value
    s = str(value).strip()
    if not s:
        return None
    s = s.split(" ")[0]
    try:
        hh, mm = s.split(":")[:2]
        return dtime(int(hh), int(mm))
    except (ValueError, TypeError):
        return None


def refresh_jadwal_harian(masjid, tanggal=None, force=False):
    """Ambil jadwal sholat dari hisab falak bila belum ada di database.

    Return objek PrayerTime (tersimpan) atau None bila gagal/tidak tersedia.
    """
    tanggal = tanggal or timezone.localdate()
    existing = PrayerTime.objects.filter(masjid=masjid, tanggal=tanggal).first()
    if existing and not force:
        return existing
    if not masjid.lat or not masjid.lng:
        return None
    key = f"jadwal:{masjid.pk}:{tanggal}"
    if cache.get(f"{key}:fail") and not existing:
        return None
    date_str = tanggal.strftime("%Y-%m-%d")
    try:
        timings = fetch_prayer_times(
            float(masjid.lat), float(masjid.lng), date_str,
            tz_offset=_tz_offset(masjid), masjid=masjid,
        )
    except Exception:
        cache.set(f"{key}:fail", True, 600)
        return existing
    defaults = {
        "imsak": _parse_jam(timings.get("Imsak")),
        "subuh": _parse_jam(timings.get("Fajr")),
        "terbit": _parse_jam(timings.get("Sunrise")),
        "dhuha": _parse_jam(timings.get("Dhuha")),
        "dzuhur": _parse_jam(timings.get("Dhuhr")),
        "ashar": _parse_jam(timings.get("Asr")),
        "maghrib": _parse_jam(timings.get("Maghrib")),
        "isya": _parse_jam(timings.get("Isha")),
        "source": "falak",
        "fetched_at": timezone.now(),
    }
    obj, created = PrayerTime.objects.update_or_create(
        masjid=masjid, tanggal=tanggal, defaults=defaults
    )
    cache.delete(f"{key}:fail")
    return PrayerTime.objects.filter(pk=obj.pk).first() or obj


def sholat_waktu_str(t):
    return t.strftime("%H:%M")


def status_sholat_saat_ini(masjid, tanggal=None):
    """Menentukan sholat yang sedang berjalan berdasarkan waktu server WIB."""
    tanggal = tanggal or timezone.now().date()
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=tanggal).first()
    if not jadwal:
        return {"status": "belum_tersedia", "jadwal": None, "waktu": None, "current": None, "next": None, "times": {}}
    now = timezone.localtime()
    waktu = now.strftime("%H:%M")
    order = ["imsak", "subuh", "terbit", "dhuha", "dzuhur", "ashar", "maghrib", "isya"]
    times = {k: sholat_waktu_str(getattr(jadwal, k)) for k in order if getattr(jadwal, k)}
    current = None
    next_ = None
    for i, k in enumerate(order):
        w = times.get(k)
        if not w:
            continue
        if w <= waktu:
            current = (k, w)
        elif next_ is None:
            next_ = (k, w)
    return {"status": current[0] if current else order[0], "jadwal": jadwal, "waktu": waktu, "current": current, "next": next_, "times": times}
