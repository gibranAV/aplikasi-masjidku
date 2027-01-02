from datetime import date as _date, datetime, timedelta, timezone as _dtz

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import formats, timezone

from accounts.decorators import tenant_required
from worship import services

from . import falak_client as falak
from . import falak_local, sky_chart
from .models import AstronomySetting, ObservationSite

HIJRI_INDEX = {
    "Muharram": 1, "Safar": 2, "Rabiul Awal": 3, "Rabiul Akhir": 4,
    "Jumadil Awal": 5, "Jumadil Akhir": 6, "Rajab": 7, "Sya'ban": 8,
    "Ramadhan": 9, "Syawal": 10, "Dzulqa'dah": 11, "Dzulhijjah": 12,
}


def _tz_offset(masjid):
    """Offset jam dari zona waktu masjid (default WIB = 7)."""
    zona = getattr(masjid, "zona_waktu", "") or "Asia/Jakarta"
    mapping = {
        "Asia/Jakarta": 7.0, "Asia/Pontianak": 7.0,
        "Asia/Makassar": 8.0, "Asia/Jayapura": 9.0,
    }
    return mapping.get(zona, 7.0)


def _setting(masjid):
    return AstronomySetting.get_for(masjid)


def _default_site(setting):
    site = setting.titik_observasi
    if site is None:
        site = ObservationSite.objects.first()
    return site


def _today_hijri_full(masjid, setting):
    """Tanggal Hijriah hari ini via hisab Skyfield (falak), fallback tabular lokal."""
    today = timezone.localdate()
    tz = _tz_offset(masjid)
    if falak.is_configured():
        dt = datetime(today.year, today.month, today.day, 12, 0, 0)
        res = falak.hijriah(
            dt.strftime("%Y-%m-%d %H:%M:%S"),
            lat=float(masjid.lat or -6.8048), lon=float(masjid.lng or 110.8405),
            elev=setting_elev(setting), tz_offset=tz, adjustment=setting.isbat_adjustment,
        )
        if res and res.get("hijriah"):
            h = res["hijriah"]
            return {
                "hari": h["tanggal"], "bulan": h["bulan_angka"],
                "tahun": h["tahun"], "bulan_nama": h["bulan_nama"],
                "teks": h["format"], "sumber": "falak",
            }
    # fallback lokal (tabular)
    tab = services._hijri_tabular(today)
    return {
        "hari": tab["hari"], "bulan": HIJRI_INDEX.get(tab["bulan"], 1),
        "tahun": tab["tahun"], "bulan_nama": tab["bulan"],
        "teks": tab["teks"], "sumber": "lokal",
    }


def setting_elev(setting):
    """Falak memakai elevasi; kita simpan tidak ada field khusus -> pakai 0 default."""
    return 0


@tenant_required
def dashboard(request):
    masjid = request.masjid
    today = timezone.localdate()
    setting = _setting(masjid)
    hijri = _today_hijri_full(masjid, setting)

    qiblat = None
    if masjid.lat and masjid.lng:
        qiblat = _kiblat_data(masjid)

    return render(request, "astronomy/dashboard.html", {
        "masjid": masjid,
        "today": today,
        "hijri": hijri,
        "hijri_bulan": hijri["bulan"],
        "hijri_tahun": hijri["tahun"],
        "hijri_label": hijri["bulan_nama"],
        "qiblat": qiblat,
        "falak_aktif": falak.is_configured(),
    })


def _kiblat_data(masjid):
    lat, lon = float(masjid.lat), float(masjid.lng)
    res = falak.kiblat(lat, lon) if falak.is_configured() else None
    if res:
        return {
            "derajat": round(float(res.get("azimuth_dari_utara_deg", 0)), 2),
            "arah": res.get("arah_kompas", ""),
            "jarak_km": res.get("jarak_ke_kabah_km"),
            "metode": res.get("metode", "Skyfield"),
            "sumber": "falak",
        }
    # fallback lokal
    return {"derajat": round(services.qibla_direction(lat, lon), 2), "arah": "",
            "jarak_km": None, "metode": "Great Circle (lokal)", "sumber": "lokal"}


@tenant_required
def kiblat(request):
    masjid = request.masjid
    if masjid.lat and masjid.lng:
        qiblat = _kiblat_data(masjid)
    else:
        qiblat = {"derajat": None, "sumber": "koordinat belum diatur"}
    return render(request, "astronomy/kiblat.html", {
        "masjid": masjid,
        "qiblat": qiblat,
    })


def _kalender_cells(items, mode, today):
    cells = []
    if not items:
        return cells
    first_greg = items[0]["tanggal_masehi"]
    try:
        yy, mm, dd = (int(x) for x in first_greg.split("-"))
        raw_wd = _date(yy, mm, dd).weekday()
    except Exception:
        raw_wd = 0
    sun_based = (raw_wd + 1) % 7
    cells.extend([{"empty": True} for _ in range(sun_based)])
    for it in items:
        g = it["tanggal_masehi"]
        h = it["hijriah"]
        gday = int(g.split("-")[2])
        hday = h["tanggal"]
        gm = int(g.split("-")[1])
        gy = int(g.split("-")[0])
        cells.append({
            "empty": False,
            "gday": gday,
            "gmonth": gm,
            "gyear": gy,
            "hday": hday,
            "weekday": it.get("hari"),
            "is_today": g == today.isoformat(),
            "awal_bulan": it.get("awal_bulan_hijriah", False),
            "primary": gday if mode == "masehi" else hday,
            "secondary": hday if mode == "masehi" else gday,
            "tip_greg": f"{gday} {GREG_MONTHS[gm - 1]} {gy}",
            "tip_hijri": h.get("format", ""),
        })
    return cells


GREG_MONTHS = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def _fmt_tanggal(iso):
    """'2026-12-11' -> '11 Desember 2026'."""
    try:
        y, m, d = (int(x) for x in iso.split("-"))
        return f"{d} {GREG_MONTHS[m - 1]} {y}"
    except (ValueError, TypeError, IndexError):
        return iso


def _greg_month_items(gy, gm, lat, lon, tz, adjustment):
    """Ambil seluruh hari satu bulan Masehi (lengkap) + padanan Hijriah."""
    data = falak.kalender_tahunan(gy, lat, lon, 0, tz, adjustment)
    if not data or not data.get("kalender"):
        return []
    return [d for d in data["kalender"] if d.get("bulan_masehi") == gm]


def _greg_cells(items, today):
    """Sel kalender Masehi murni (mulai tanggal 1), dengan tooltip Hijriah."""
    if not items:
        return []
    cells = []
    first_greg = items[0]["tanggal_masehi"]
    try:
        yy, mm, dd = (int(x) for x in first_greg.split("-"))
        raw_wd = _date(yy, mm, dd).weekday()
    except Exception:
        raw_wd = 0
    sun_based = (raw_wd + 1) % 7
    cells.extend([{"empty": True} for _ in range(sun_based)])
    for it in items:
        g = it["tanggal_masehi"]
        h = it["hijriah"]
        gday = int(g.split("-")[2])
        gy, gm = int(g.split("-")[0]), int(g.split("-")[1])
        cells.append({
            "empty": False,
            "gday": gday,
            "gmonth": gm,
            "gyear": gy,
            "hday": h["tanggal"],
            "weekday": it.get("hari"),
            "is_today": g == today.isoformat(),
            "awal_bulan": it.get("awal_bulan_hijriah", False),
            "primary": gday,
            "secondary": h["tanggal"],
            "tip_greg": f"{gday} {GREG_MONTHS[gm - 1]} {gy}",
            "tip_hijri": h.get("format", ""),
        })
    return cells


@tenant_required
def kalender(request):
    masjid = request.masjid
    setting = _setting(masjid)
    today = timezone.localdate()
    hijri_months = services.hijri_months()
    tz = _tz_offset(masjid)
    lat = float(masjid.lat or -6.8048)
    lon = float(masjid.lng or 110.8405)

    mode = request.GET.get("mode", "masehi")
    if mode not in ("masehi", "hijri"):
        mode = "masehi"

    hijri = _today_hijri_full(masjid, setting)

    cells = []
    greg_label = ""
    title = ""
    subtitle = ""
    prev_qs = next_qs = ""

    if mode == "masehi":
        # Kalender Masehi murni: navigasi per bulan Masehi
        try:
            gm = int(request.GET.get("gm") or today.month)
        except (TypeError, ValueError):
            gm = today.month
        try:
            gy = int(request.GET.get("gy") or today.year)
        except (TypeError, ValueError):
            gy = today.year
        if gm < 1 or gm > 12:
            gm = today.month
        # prev/next bulan Masehi
        if gm == 1:
            pgm, pgy = 12, gy - 1
        else:
            pgm, pgy = gm - 1, gy
        if gm == 12:
            ngm, ngy = 1, gy + 1
        else:
            ngm, ngy = gm + 1, gy
        prev_qs = f"?mode=masehi&gm={pgm}&gy={pgy}"
        next_qs = f"?mode=masehi&gm={ngm}&gy={ngy}"

        if falak.is_configured():
            items = _greg_month_items(gy, gm, lat, lon, tz, setting.isbat_adjustment)
            cells = _greg_cells(items, today)
            if items:
                h0 = items[0]["hijriah"]["format"]
                h1 = items[-1]["hijriah"]["format"]
                subtitle = f"{h0}  –  {h1}"
        title = f"{GREG_MONTHS[gm - 1]} {gy}"
        context_extra = {"gm": gm, "gy": gy}
    else:
        # Kalender Hijriah: navigasi per bulan Hijriah
        def_bulan = hijri["bulan"]
        def_tahun = hijri["tahun"]
        try:
            bulan = int(request.GET.get("bulan") or def_bulan)
        except (TypeError, ValueError):
            bulan = def_bulan
        try:
            tahun = int(request.GET.get("tahun") or def_tahun)
        except (TypeError, ValueError):
            tahun = def_tahun
        if bulan < 1 or bulan > 12:
            bulan = def_bulan
        if bulan == 1:
            prev_bulan, prev_tahun = 12, tahun - 1
        else:
            prev_bulan, prev_tahun = bulan - 1, tahun
        if bulan == 12:
            next_bulan, next_tahun = 1, tahun + 1
        else:
            next_bulan, next_tahun = bulan + 1, tahun
        prev_qs = f"?mode=hijri&bulan={prev_bulan}&tahun={prev_tahun}"
        next_qs = f"?mode=hijri&bulan={next_bulan}&tahun={next_tahun}"

        if falak.is_configured():
            year_greg = _guess_greg_year(tahun, bulan)
            items = _collect_month_items(
                bulan, tahun, year_greg, lat, lon, tz, setting.isbat_adjustment
            )
            cells = _kalender_cells(items, "hijri", today)
            if items:
                greg_label = (
                    f"{_fmt_tanggal(items[0]['tanggal_masehi'])} – "
                    f"{_fmt_tanggal(items[-1]['tanggal_masehi'])}"
                )
        title = f"{hijri_months[bulan - 1]} {tahun} H"
        subtitle = greg_label
        context_extra = {"bulan": bulan, "tahun": tahun}

    return render(request, "astronomy/kalender.html", {
        "masjid": masjid,
        "today": today,
        "mode": mode,
        "title": title,
        "subtitle": subtitle,
        "prev_qs": prev_qs,
        "next_qs": next_qs,
        "cells": cells,
        "falak_aktif": falak.is_configured(),
        **context_extra,
    })


def _guess_greg_year(hijri_year, hijri_month):
    """Perkiraan tahun Masehi untuk tahun Hijriah (kasar ~0.97 rasio)."""
    return int(hijri_year * 0.9702) + 622


def _collect_month_items(bulan, tahun, year_greg, lat, lon, tz, adjustment):
    """Kumpulkan seluruh hari satu bulan Hijriah, tahan lintas batas tahun Masehi."""
    by_date = {}
    for gy in (year_greg - 1, year_greg, year_greg + 1):
        data = falak.kalender_tahunan(gy, lat, lon, 0, tz, adjustment)
        if not data or not data.get("kalender"):
            continue
        for d in data["kalender"]:
            h = d.get("hijriah") or {}
            if h.get("bulan_angka") == bulan and h.get("tahun") == tahun:
                by_date[d["tanggal_masehi"]] = d
    return [by_date[k] for k in sorted(by_date)]


@tenant_required
def hisab(request):
    masjid = request.masjid
    setting = _setting(masjid)
    hijri_months = services.hijri_months()
    hijri = _today_hijri_full(masjid, setting)
    tz = _tz_offset(masjid)

    sites = ObservationSite.objects.all()
    site_default = _default_site(setting)

    diproses = request.GET.get("proses") == "1"
    hasil = None
    site_selected = site_default
    tanggal_rukyat = request.GET.get("tanggal") or timezone.localdate().isoformat()

    if diproses:
        site_id = request.GET.get("site")
        if site_id:
            site_selected = sites.filter(pk=site_id).first() or site_default
        if site_selected and falak.is_configured():
            res = falak.hilal(
                tanggal_rukyat,
                lat=float(site_selected.lat), lon=float(site_selected.lon),
                elev=site_selected.elevasi_m, tz_offset=tz,
                temp_c=float(setting.suhu_c), pressure_mbar=float(setting.tekanan_mbar),
            )
            if res:
                hasil = _render_hilal(res, site_selected, hijri)
                # lengkapi koordinat ekliptika & diagram
                sunset_iso = res.get("matahari_terbenam", {}).get("utc")
                if sunset_iso and falak_local.available():
                    try:
                        t_utc = datetime.fromisoformat(sunset_iso.replace("Z", "+00:00"))
                        eklipt = falak_local.posisi_ekliptika(t_utc)
                        if eklipt:
                            hasil["ekliptika"] = eklipt
                    except (ValueError, TypeError):
                        pass
                hasil["chart_url"] = (
                    f"{reverse('astronomy:hilal_chart')}?site={site_selected.pk}"
                    f"&tanggal={tanggal_rukyat}"
                )

    hilal_card = None
    if hasil:
        hijri_rukyat = hijri
        try:
            hijri_rukyat = services.hijri_date(_date.fromisoformat(tanggal_rukyat), masjid)
        except (ValueError, TypeError):
            pass
        hilal_card = _hilal_card(hasil, (hijri_rukyat or {}).get("teks"), _zona_label(tz))

    return render(request, "astronomy/hisab.html", {
        "masjid": masjid,
        "hijri_months": hijri_months,
        "sites": sites,
        "site_selected": site_selected,
        "tanggal_rukyat": tanggal_rukyat,
        "hijri": hijri,
        "diproses": diproses,
        "hisab": hasil,
        "hilal_card": hilal_card,
        "zona": _zona_label(tz),
        "falak_aktif": falak.is_configured(),
        "lokal_aktif": falak_local.available(),
    })


def _fmt_jam(iso):
    """'2027-01-07T18:16:56+07:00' -> '18:16'."""
    if not iso:
        return "-"
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M")
    except (ValueError, TypeError):
        return iso


def _parse_iso(value):
    """Ubah string ISO menjadi datetime; kembalikan None bila tidak valid."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def _zona_label(tz_offset):
    """7 -> WIB, 8 -> WITA, 9 -> WIT."""
    try:
        jam = int(round(float(tz_offset)))
    except (TypeError, ValueError):
        return "WIB"
    return {7: "WIB", 8: "WITA", 9: "WIT"}.get(jam, f"UTC+{jam}")


def _first(*values):
    for nilai in values:
        if nilai not in (None, ""):
            return nilai
    return None


def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@tenant_required
def hilal_chart(request):
    """Unduh PNG diagram visibilitas hilal untuk titik & tanggal terpilih."""
    masjid = request.masjid
    setting = _setting(masjid)
    tz = _tz_offset(masjid)
    tanggal_rukyat = request.GET.get("tanggal") or timezone.localdate().isoformat()
    site = None
    site_id = request.GET.get("site")
    if site_id:
        site = ObservationSite.objects.filter(pk=site_id).first()
    if site is None:
        site = _default_site(setting)

    if not (site and falak.is_configured()):
        return HttpResponse("Data tidak tersedia untuk membuat diagram.", status=404,
                            content_type="text/plain; charset=utf-8")

    res = falak.hilal(
        tanggal_rukyat, lat=float(site.lat), lon=float(site.lon),
        elev=site.elevasi_m, tz_offset=tz,
        temp_c=float(setting.suhu_c), pressure_mbar=float(setting.tekanan_mbar),
    )
    if not res:
        return HttpResponse("Gagal mengambil data hilal.", status=502,
                            content_type="text/plain; charset=utf-8")

    data = _render_hilal(res, site, None)
    if not falak_local.available():
        # tetap bisa render tanpa koordinat ekliptika
        pass

    png = sky_chart.render_visibility_png(
        tinggi_bulan=data["tinggi"],
        elongasi=data["elongasi"],
        azimuth_bulan=(res.get("posisi_bulan", {}) or {}).get("azimuth_deg", 0),
        azimuth_matahari=(res.get("posisi_matahari", {}) or {}).get("azimuth_deg", 0),
        umur_jam=data["umur_jam"],
        iluminasi=data.get("iluminasi"),
        terlihat=bool(data["visible"]),
        lokasi=f"{site.nama}" + (f", {site.provinsi}" if site.provinsi else ""),
        tanggal=tanggal_rukyat,
        site_label="",
        kriteria_alt_ok=data["tinggi_ok"],
        kriteria_elong_ok=data["elong_ok"],
    )
    resp = HttpResponse(png, content_type="image/png")
    resp["Content-Disposition"] = f'inline; filename="visibilitas-hilal-{tanggal_rukyat}.png"'
    resp["Cache-Control"] = "no-store"
    return resp


@tenant_required
def hisab_desain(request, versi):
    """Pratinjau 3 alternatif desain kartu visibilitas hilal (data contoh)."""
    if versi not in (1, 2, 3):
        raise Http404("Desain tidak tersedia")
    demo = {
        "hari": "Kamis",
        "tanggal": "7 Januari 2027",
        "tanggal_label": "Kamis, 7 Januari 2027",
        "hijri": "29 Jumadil Akhir 1448 H",
        "site": "Pantai Anyar",
        "provinsi": "Banten",
        "sunset": "18:16",
        "moonset": "18:58",
        "lag": "42 menit",
        "lag_txt": "42 menit",
        "tinggi_txt": "4,28°",
        "elongasi_txt": "7,35°",
        "umur_txt": "20,5 jam",
        "iluminasi_txt": "1,8%",
        "az_bulan": "248,6°",
        "az_matahari": "245,1°",
        "az_bulan_txt": "248,6°",
        "az_matahari_txt": "245,1°",
        "ijtima_tanggal": "Kamis, 7 Januari 2027",
        "ijtima_jam": "04:30",
        "ijtima_zona": "WIB",
        "ijtima_utc": "6 Jan 2027 · 21:30 UTC",
        "status": "Berpotensi terlihat",
        "visible": True,
        "tinggi_ok": True,
        "elong_ok": True,
        "ijtima_ok": True,
        "bar_tinggi": 71,
        "bar_elongasi": 61,
        "bar_umur": 85,
        "bar_alt": 71,
        "bar_elong": 61,
        "keterangan": "Seluruh ambang kriteria Neo MABIMS terpenuhi pada malam ini.",
        "chart_url": "",
    }
    return render(request, "astronomy/hisab_desain.html", {
        "masjid": request.masjid,
        "versi": versi,
        "demo": demo,
    })


def _fmt_deg(value):
    return f"{value:.2f}".replace(".", ",") + "°" if value is not None else "-"


def _fmt_deg1(value):
    return f"{value:.1f}".replace(".", ",") + "°" if value is not None else "-"


def _fmt_persen(value):
    return f"{value:.1f}".replace(".", ",") + "%" if value is not None else ""


def _fmt_umur(value):
    return f"{value:.1f}".replace(".", ",") + " jam" if value is not None else "-"


def _hilal_card(h, hijri_teks, zona):
    """Bentuk data siap tampil untuk kartu visibilitas desain Scientific."""
    site = h.get("site")
    tgl = h.get("tanggal_dt")
    ij = h.get("ijtima")
    ij_utc = h.get("ijtima_utc")
    if ij and timezone.is_aware(ij):
        ij = timezone.localtime(ij)
    if ij_utc:
        ij_utc = ij_utc.astimezone(_dtz.utc)
    return {
        "tanggal_label": formats.date_format(tgl, "l, j F Y") if tgl else (h.get("tanggal") or "-"),
        "hijri": hijri_teks or "",
        "site": getattr(site, "nama", "") or "",
        "provinsi": getattr(site, "provinsi", "") or "",
        "sunset": h.get("sunset") or "-",
        "moonset": h.get("moonset") or "",
        "status": "Berpotensi terlihat" if h.get("visible") else "Tidak terlihat",
        "visible": bool(h.get("visible")),
        "tinggi_txt": _fmt_deg(h.get("tinggi")),
        "elongasi_txt": _fmt_deg(h.get("elongasi")),
        "umur_txt": _fmt_umur(h.get("umur_jam")),
        "iluminasi_txt": _fmt_persen(h.get("iluminasi")),
        "az_bulan_txt": _fmt_deg1(h.get("az_bulan")),
        "az_matahari_txt": _fmt_deg1(h.get("az_matahari")),
        "lag_txt": f"{h['lag_menit']} menit" if h.get("lag_menit") is not None else "",
        "ijtima_tanggal": formats.date_format(ij, "l, j F Y") if ij else "",
        "ijtima_jam": ij.strftime("%H:%M") if ij else "",
        "ijtima_zona": zona,
        "ijtima_utc": (
            formats.date_format(ij_utc, "j M Y") + " \u00b7 " + ij_utc.strftime("%H:%M") + " UTC"
        ) if ij_utc else "",
        "tinggi_ok": bool(h.get("tinggi_ok")),
        "elong_ok": bool(h.get("elong_ok")),
        "ijtima_ok": bool(h.get("ijtima_ok")),
        "bar_alt": h.get("bar_alt") or 0,
        "bar_elong": h.get("bar_elong") or 0,
        "keterangan": h.get("keterangan") or "",
        "chart_url": h.get("chart_url") or "",
    }


def _render_hilal(res, site, hijri):
    """Normalisasi respons /api/falak/hilal ke bentuk template."""
    m = res.get("mabims", {})
    bulan = res.get("posisi_bulan", {})
    elong = res.get("elongasi", {})
    alt = float(bulan.get("altitude_hakiki_deg") or 0)
    elg = float(elong.get("geosentris_deg") or 0)

    # Ijtima' = waktu konjungsi. API bisa mengirim objek {lokal, utc} atau string ISO.
    ij_raw = res.get("ijtima_terdekat")
    if isinstance(ij_raw, str):
        ijtima_lokal, ijtima_utc = _parse_iso(ij_raw), None
    elif isinstance(ij_raw, dict):
        ijtima_lokal = _parse_iso(ij_raw.get("lokal") or ij_raw.get("utc"))
        ijtima_utc = _parse_iso(ij_raw.get("utc"))
    else:
        ijtima_lokal, ijtima_utc = None, None

    tgl_raw = res.get("parameter", {}).get("tanggal")
    try:
        tanggal_dt = _date.fromisoformat(tgl_raw) if tgl_raw else None
    except (ValueError, TypeError):
        tanggal_dt = None

    # Iluminasi bisa berupa angka atau objek; ambil bentuk yang tersedia.
    ilum_raw = res.get("iluminasi")
    if isinstance(ilum_raw, dict):
        iluminasi = _as_float(_first(ilum_raw.get("persen"), ilum_raw.get("percent"), ilum_raw.get("nilai")))
    else:
        iluminasi = _as_float(ilum_raw)
    if iluminasi is None:
        iluminasi = _as_float(_first(bulan.get("iluminasi_persen"), bulan.get("iluminasi")))

    az_bulan = _as_float(bulan.get("azimuth_deg"))
    az_matahari = _as_float((res.get("posisi_matahari") or {}).get("azimuth_deg"))

    sunset_dt = _parse_iso((res.get("matahari_terbenam") or {}).get("lokal"))
    moonset_raw = _first(res.get("bulan_terbenam"), res.get("terbenam_bulan"))
    if isinstance(moonset_raw, dict):
        moonset_dt = _parse_iso(_first(moonset_raw.get("lokal"), moonset_raw.get("utc")))
    else:
        moonset_dt = _parse_iso(moonset_raw)
    lag_menit = _as_float(res.get("lag_menit"))
    if lag_menit is None and sunset_dt and moonset_dt:
        lag_menit = (moonset_dt - sunset_dt).total_seconds() / 60

    return {
        "tanggal": tgl_raw,
        "tanggal_dt": tanggal_dt,
        "sunset": _fmt_jam(res.get("matahari_terbenam", {}).get("lokal")),
        "moonset": moonset_dt.strftime("%H:%M") if moonset_dt else "",
        "lag_menit": int(round(lag_menit)) if lag_menit is not None else None,
        "tinggi": round(alt, 3),
        "elongasi": round(elg, 3),
        "umur_jam": round(float(res.get("umur_bulan_jam") or 0), 1),
        "iluminasi": round(iluminasi, 2) if iluminasi is not None else None,
        "az_bulan": round(az_bulan, 1) if az_bulan is not None else None,
        "az_matahari": round(az_matahari, 1) if az_matahari is not None else None,
        "ijtima": ijtima_lokal,
        "ijtima_utc": ijtima_utc,
        "ijtima_jam": _fmt_jam((ij_raw or {}).get("lokal") if isinstance(ij_raw, dict) else ij_raw),
        "tinggi_ok": m.get("tinggi_min_3_deg"),
        "elong_ok": m.get("elongasi_geo_min_6_4_deg"),
        "ijtima_ok": m.get("ijtima_sebelum_maghrib"),
        "visible": m.get("imkan_rukyat"),
        "keterangan": m.get("keterangan", ""),
        "bar_alt": min(100, round(max(0, alt) / 6 * 100)),
        "bar_elong": min(100, round(max(0, elg) / 12 * 100)),
        "site": site,
    }


@tenant_required
def gerhana(request):
    masjid = request.masjid
    try:
        tahun = int(request.GET.get("tahun") or timezone.localdate().year)
    except (TypeError, ValueError):
        tahun = timezone.localdate().year
    tz = _tz_offset(masjid)
    tzinfo = _dtz(timedelta(hours=tz))

    def _local(dt_utc):
        if dt_utc is None:
            return ""
        return dt_utc.astimezone(tzinfo).strftime("%d %b %Y · %H:%M")

    def _utc(dt_utc):
        if dt_utc is None:
            return ""
        return dt_utc.strftime("%d %b %Y · %H:%M UTC")

    daftar = []

    # Sumber utama: perhitungan lokal (fase lengkap awal/puncak/akhir)
    lokal = falak_local.gerhana_bulan(tahun) if falak_local.available() else []
    if lokal:
        for g in lokal:
            daftar.append({
                "jenis": g["jenis"],
                "jenis_id": g["jenis_id"],
                "awal": _local(g["awal"]), "awal_utc": _utc(g["awal"]),
                "puncak": _local(g["puncak"]), "puncak_utc": _utc(g["puncak"]),
                "akhir": _local(g["akhir"]), "akhir_utc": _utc(g["akhir"]),
                "umbra_mulai": _local(g["umbra_mulai"]),
                "umbra_selesai": _local(g["umbra_selesai"]),
                "total": g["jenis"] == "total",
                "fase": [
                    {"kontak": f["kontak"], "waktu": _local(f["waktu"]),
                     "waktu_utc": _utc(f["waktu"])}
                    for f in g["fase"]
                ],
                "sumber": "lokal",
            })
    elif falak.is_configured():
        # Fallback: API falak (hanya puncak)
        res = falak.gerhana_tahun(tahun)
        if res:
            for g in res.get("gerhana", []):
                puncak = None
                try:
                    puncak = datetime.fromisoformat(g["puncak_utc"].replace("Z", "+00:00"))
                except Exception:
                    pass
                daftar.append({
                    "jenis": g.get("jenis"),
                    "jenis_id": g.get("jenis_indonesia"),
                    "awal": "-", "awal_utc": "-",
                    "puncak": _local(puncak), "puncak_utc": _utc(puncak),
                    "akhir": "-", "akhir_utc": "-",
                    "umbra_mulai": "", "umbra_selesai": "",
                    "total": g.get("jenis") == "total",
                    "fase": [],
                    "sumber": "api",
                })

    return render(request, "astronomy/gerhana.html", {
        "masjid": masjid,
        "tahun": tahun,
        "prev_tahun": tahun - 1,
        "next_tahun": tahun + 1,
        "daftar": daftar,
        "falak_aktif": falak.is_configured(),
        "lokal_aktif": falak_local.available(),
    })


@tenant_required
def pengaturan(request):
    masjid = request.masjid
    setting = _setting(masjid)
    sites = ObservationSite.objects.all()
    saved = False
    if request.method == "POST":
        setting.titik_observasi = sites.filter(pk=request.POST.get("titik_observasi")).first()
        setting.suhu_c = _dec(request.POST.get("suhu_c"), 27)
        setting.tekanan_mbar = _dec(request.POST.get("tekanan_mbar"), 1010)
        setting.isbat_adjustment = _int(request.POST.get("isbat_adjustment"), 0)
        setting.save()
        saved = True

    return render(request, "astronomy/pengaturan.html", {
        "masjid": masjid,
        "setting": setting,
        "sites": sites,
        "saved": saved,
        "falak_aktif": falak.is_configured(),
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
