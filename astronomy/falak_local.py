"""Perhitungan falak lokal (Skyfield + ephemeris DE440s).

Melengkapi data yang tidak disediakan service falak:
- Fase gerhana bulan lengkap (awal/puncak/akhir + kontak umbra/penumbra)
- Koordinat ekliptika matahari & bulan (longitude, latitude, RA, deklinasi)
- Diagram visibilitas hilal (PNG) berbasis altitude/azimuth.
"""

from __future__ import annotations

import math
import threading
from datetime import datetime, timezone as _dtz
from pathlib import Path

from django.conf import settings

_lock = threading.Lock()
_ts = None
_eph = None
_earth = None
_sun = None
_moon = None
_loaded = False
_GERHANA_CACHE = {}


def _data_path():
    p = getattr(settings, "FALAK_EPHEMERIS_PATH", None)
    if p:
        return Path(p)
    return Path(__file__).resolve().parent / "data" / "de440s.bsp"


def _ensure():
    global _ts, _eph, _earth, _sun, _moon, _loaded
    if _loaded:
        return True
    with _lock:
        if _loaded:
            return True
        try:
            from skyfield.api import load, load_file

            path = _data_path()
            if not path.exists():
                return False
            _ts = load.timescale()
            _eph = load_file(str(path))
            _earth, _sun, _moon = _eph["earth"], _eph["sun"], _eph["moon"]
            _loaded = True
            return True
        except Exception:
            return False


def available():
    return _ensure()


def _sep_from_antisolar(t):
    """Separasi bulan dari titik antisolar (derajat) = 180 - elongasi geosentris."""
    sun_app = _earth.at(t).observe(_sun).apparent()
    moon_app = _earth.at(t).observe(_moon).apparent()
    elong = moon_app.separation_from(sun_app).degrees
    import numpy as np
    return 180.0 - np.asarray(elong)


def _shadow_edge(center_tt, target_deg, direction, max_minutes=330):
    """Waktu saat separasi antisolar melewati target_deg dari dalam bayangan."""
    def f(tt):
        return float(_sep_from_antisolar(_ts.tt_jd(float(tt)))) - target_deg

    if f(center_tt) >= 0:
        return None

    step = 1.0 / 1440.0
    inside = float(center_tt)
    for k in range(1, max_minutes + 1):
        tt = float(center_tt) + direction * k * step
        if f(tt) >= 0:
            lo, hi = inside, tt
            for _ in range(48):
                mid = (lo + hi) / 2.0
                if f(mid) >= 0:
                    hi = mid
                else:
                    lo = mid
            return _ts.tt_jd((lo + hi) / 2.0)
        inside = tt
    return None


def gerhana_bulan(year):
    """Daftar gerhana bulan lengkap dengan fase kontak untuk satu tahun."""
    if not _ensure():
        return []
    if year in _GERHANA_CACHE:
        return _GERHANA_CACHE[year]

    from skyfield import eclipselib

    t0 = _ts.utc(year, 1, 1)
    t1 = _ts.utc(year + 1, 1, 1)
    times, codes, details = eclipselib.lunar_eclipses(t0, t1, _eph)
    if len(times) == 0:
        _GERHANA_CACHE[year] = []
        return []

    hasil = []
    for i, (ti, code) in enumerate(zip(times, codes)):
        eclipse_type = eclipselib.LUNAR_ECLIPSES[int(code)].lower()
        jenis_id = {
            "penumbral": "Gerhana Bulan Penumbra",
            "partial": "Gerhana Bulan Sebagian",
            "total": "Gerhana Bulan Total",
        }.get(eclipse_type, eclipse_type.capitalize())

        # Radius sudut aktual pada puncak (radian -> derajat), bukan ambang tetap.
        bulan_r = float(details["moon_radius_radians"][i])
        penumbra_r = float(details["penumbra_radius_radians"][i])
        umbra_r = float(details["umbra_radius_radians"][i])
        target_penumbra = math.degrees(penumbra_r + bulan_r)
        target_umbra = math.degrees(umbra_r + bulan_r)

        awal = _shadow_edge(ti.tt, target_penumbra, -1)
        akhir = _shadow_edge(ti.tt, target_penumbra, +1)

        umulai = umakhir = None
        if float(details["umbral_magnitude"][i]) > 0:
            umulai = _shadow_edge(ti.tt, target_umbra, -1)
            umakhir = _shadow_edge(ti.tt, target_umbra, +1)

        def waktu(t):
            return t.utc_datetime() if t is not None else None

        fase = []
        if awal is not None:
            fase.append({"kontak": "Penumbra mulai", "waktu": awal.utc_datetime()})
        if umulai is not None:
            fase.append({"kontak": "Umbra mulai", "waktu": umulai.utc_datetime()})
        fase.append({"kontak": "Puncak", "waktu": ti.utc_datetime()})
        if umakhir is not None:
            fase.append({"kontak": "Umbra selesai", "waktu": umakhir.utc_datetime()})
        if akhir is not None:
            fase.append({"kontak": "Penumbra selesai", "waktu": akhir.utc_datetime()})

        hasil.append({
            "jenis": eclipse_type,
            "jenis_id": jenis_id,
            "awal": waktu(awal),
            "umbra_mulai": waktu(umulai),
            "puncak": ti.utc_datetime(),
            "umbra_selesai": waktu(umakhir),
            "akhir": waktu(akhir),
            "fase": fase,
        })

    _GERHANA_CACHE[year] = hasil
    return hasil


def posisi_ekliptika(t_utc):
    """Longitude/latitude ekliptika (geosentris) matahari & bulan + jarak."""
    if not _ensure():
        return None
    if t_utc.tzinfo is None:
        t_utc = t_utc.replace(tzinfo=_dtz.utc)
    t = _ts.from_datetime(t_utc)
    from skyfield.framelib import ecliptic_frame

    sun_app = _earth.at(t).observe(_sun).apparent()
    moon_app = _earth.at(t).observe(_moon).apparent()
    lat_s, lon_s, dist_s = sun_app.frame_latlon(ecliptic_frame)
    lat_m, lon_m, dist_m = moon_app.frame_latlon(ecliptic_frame)
    ra_s, dec_s, _ = sun_app.radec()
    ra_m, dec_m, _ = moon_app.radec()
    return {
        "matahari": {
            "longitude": round(lon_s.degrees % 360, 5),
            "latitude": round(lat_s.degrees, 5),
            "ra_jam": round(ra_s.hours, 5),
            "deklinasi": round(dec_s.degrees, 5),
            "jarak_km": round(dist_s.km, 1),
        },
        "bulan": {
            "longitude": round(lon_m.degrees % 360, 5),
            "latitude": round(lat_m.degrees, 5),
            "ra_jam": round(ra_m.hours, 5),
            "deklinasi": round(dec_m.degrees, 5),
            "jarak_km": round(dist_m.km, 1),
        },
    }
