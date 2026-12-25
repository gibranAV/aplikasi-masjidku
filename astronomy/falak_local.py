"""Perhitungan falak lokal (Skyfield + ephemeris DE440s).

Melengkapi data yang tidak disediakan service falak:
- Fase gerhana bulan lengkap (awal/puncak/akhir + kontak umbra/penumbra)
- Koordinat ekliptika matahari & bulan (longitude, latitude, RA, deklinasi)
- Diagram visibilitas hilal (PNG) berbasis altitude/azimuth.
"""

from __future__ import annotations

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

# Radius sudut (derajat) untuk kontak gerhana (nilai standar)
PENUMBRA_SEP = 1.46   # penumbra + radius bulan
UMBRA_SEP = 0.96      # umbra + radius bulan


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


def _contact_times(year, threshold):
    """Waktu (Skyfield) saat separasi antisolar melewati `threshold` (masuk/keluar)."""
    from skyfield import almanac
    import numpy as np

    t0 = _ts.utc(year, 1, 1)
    t1 = _ts.utc(year + 1, 1, 1)

    def inside(t):
        return (_sep_from_antisolar(t) <= threshold).astype(int)

    inside.step_days = 0.02
    times, flags = almanac.find_discrete(t0, t1, inside)
    # flags: 1 = mulai kontak, 0 = berakhir
    starts = [t for t, f in zip(times, flags) if f == 1]
    ends = [t for t, f in zip(times, flags) if f == 0]
    return starts, ends


def gerhana_bulan(year):
    """Daftar gerhana bulan lengkap dengan fase kontak untuk satu tahun."""
    if not _ensure():
        return []
    from skyfield import eclipselib

    t0 = _ts.utc(year, 1, 1)
    t1 = _ts.utc(year + 1, 1, 1)
    times, codes, details = eclipselib.lunar_eclipses(t0, t1, _eph)
    if len(times) == 0:
        return []

    # Kontak penumbra & umbra (list Skyfield times)
    pen_start, pen_end = _contact_times(year, PENUMBRA_SEP)
    umb_start, umb_end = _contact_times(year, UMBRA_SEP)

    def nearest(cands, target_tt):
        if not cands:
            return None
        best = min(cands, key=lambda t: abs(t.tt - target_tt))
        return best

    hasil = []
    for ti, code in zip(times, codes):
        eclipse_type = eclipselib.LUNAR_ECLIPSES[int(code)].lower()
        jenis_id = {
            "penumbral": "Gerhana Bulan Penumbra",
            "partial": "Gerhana Bulan Sebagian",
            "total": "Gerhana Bulan Total",
        }.get(eclipse_type, eclipse_type.capitalize())

        # Cari kontak sekitar puncak (±0.4 hari)
        window = 0.4
        cand_ps = [t for t in pen_start if abs(t.tt - ti.tt) < window]
        cand_pe = [t for t in pen_end if abs(t.tt - ti.tt) < window]
        cand_us = [t for t in umb_start if abs(t.tt - ti.tt) < window]
        cand_ue = [t for t in umb_end if abs(t.tt - ti.tt) < window]

        awal = min(cand_ps, key=lambda t: t.tt) if cand_ps else None
        akhir = max(cand_pe, key=lambda t: t.tt) if cand_pe else None
        umulai = min(cand_us, key=lambda t: t.tt) if cand_us else None
        umakhir = max(cand_ue, key=lambda t: t.tt) if cand_ue else None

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
            "awal": awal.utc_datetime() if awal is not None else None,
            "umbra_mulai": umulai.utc_datetime() if umulai is not None else None,
            "puncak": ti.utc_datetime(),
            "umbra_selesai": umakhir.utc_datetime() if umakhir is not None else None,
            "akhir": akhir.utc_datetime() if akhir is not None else None,
            "fase": fase,
        })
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
