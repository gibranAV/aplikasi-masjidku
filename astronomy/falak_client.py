"""Klien HTTP untuk service skyfield-falak-api.

Semua panggilan ke API Ilmu Falak (kiblat, hilal, sholat, gerhana, kalender,
hijriah) lewat modul ini. Hasil di-cache singkat untuk mengurangi beban.
"""

from __future__ import annotations

import logging

import httpx
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

CACHE_TTL = 60 * 30  # 30 menit


def _base():
    return (getattr(settings, "FALAK_API_BASE", "") or "").rstrip("/")


def _timeout():
    return getattr(settings, "FALAK_API_TIMEOUT", 20)


def is_configured():
    return bool(_base())


def _get(path, params, cache_key=None):
    """GET ke API falak. Mengembalikan dict JSON atau None bila gagal."""
    base = _base()
    if not base:
        return None
    if cache_key:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
    try:
        r = httpx.get(f"{base}{path}", params=params, timeout=_timeout())
        r.raise_for_status()
        data = r.json()
        if cache_key:
            cache.set(cache_key, data, CACHE_TTL)
        return data
    except Exception as exc:  # noqa: BLE001
        logger.warning("falak_api gagal %s: %s", path, exc)
        return None


def health():
    return _get("/health", {})


def kiblat(lat, lon, cache=True):
    params = {"lat": float(lat), "lon": float(lon)}
    key = f"falak:kiblat:{round(float(lat), 4)}:{round(float(lon), 4)}" if cache else None
    return _get("/api/falak/kiblat", params, key)


def sholat(date_str, lat, lon, elev=0, tz_offset=7, subuh_angle=-20,
           isya_angle=-18, ihtiyati_min=2):
    params = {
        "date": date_str, "lat": float(lat), "lon": float(lon),
        "elev": float(elev or 0), "tz_offset": float(tz_offset),
        "subuh_angle": float(subuh_angle), "isya_angle": float(isya_angle),
        "ihtiyati_min": int(ihtiyati_min),
    }
    key = "falak:sholat:" + ":".join(
        str(round(float(params[k]), 3)) for k in
        ("lat", "lon", "elev", "tz_offset", "subuh_angle", "isya_angle", "ihtiyati_min")
    ) + ":" + str(date_str)
    return _get("/api/falak/shalat", params, key)


def hilal(date_str, lat, lon, elev=0, tz_offset=7, temp_c=27, pressure_mbar=1010):
    params = {
        "date": date_str, "lat": float(lat), "lon": float(lon),
        "elev": float(elev or 0), "tz_offset": float(tz_offset),
        "temp_c": float(temp_c or 27), "pressure_mbar": float(pressure_mbar or 1010),
    }
    key = "falak:hilal:" + ":".join(
        str(round(float(params[k]), 3)) for k in ("lat", "lon", "elev", "tz_offset", "temp_c", "pressure_mbar")
    ) + ":" + str(date_str)
    return _get("/api/falak/hilal", params, key)


def gerhana_tahun(year):
    return _get("/api/falak/gerhana/bulan", {"year": int(year)}, f"falak:gerhana:{year}")


def kalender_tahunan(year, lat=-6.8048, lon=110.8405, elev=15, tz_offset=7, adjustment=0):
    params = {
        "year": int(year), "lat": float(lat), "lon": float(lon),
        "elev": float(elev or 0), "tz_offset": float(tz_offset), "adjustment": int(adjustment),
    }
    key = f"falak:kalender:{year}:{round(float(lat),3)}:{round(float(lon),3)}:{int(adjustment)}"
    return _get("/api/falak/kalender/tahunan", params, key)


def hijriah(datetime_str, lat=-6.8048, lon=110.8405, elev=15, tz_offset=7, adjustment=0):
    params = {
        "datetime_str": datetime_str, "lat": float(lat), "lon": float(lon),
        "elev": float(elev or 0), "tz_offset": float(tz_offset), "adjustment": int(adjustment),
    }
    return _get("/api/falak/hijriah", params, None)
