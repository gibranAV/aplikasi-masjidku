"""Generator diagram visibilitas hilal (PNG) bergaya khas aplikasi.

Desain: panel langit gelap, garis horizon tegas, posisi matahari (di horizon)
dan bulan sesuai altitude & pemisahan elongasi, plus anotasi kriteria.
Tidak meniru tampilan mabim.dev.
"""

from __future__ import annotations

import io
import math

from PIL import Image, ImageDraw, ImageFont

# Palet
BG_TOP = (10, 40, 33)
BG_BOT = (26, 58, 46)
HORIZON = (212, 175, 55)
GRID = (58, 92, 78)
SUN = (243, 200, 90)
SUN_GLOW = (243, 200, 90, 60)
MOON = (232, 226, 210)
MOON_SHADOW = (150, 150, 140)
TEXT = (238, 243, 239)
TEXT_DIM = (150, 175, 162)
OK = (110, 224, 160)
NO = (244, 130, 145)
WHITE = (255, 255, 255)


def _font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
             "arialbd.ttf" if bold else "arial.ttf",
             "Arial Bold.ttf" if bold else "Arial.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _vgradient(w, h, top, bot):
    img = Image.new("RGB", (w, h), bot)
    px = img.load()
    for y in range(h):
        f = y / max(1, h - 1)
        r = int(top[0] + (bot[0] - top[0]) * f)
        g = int(top[1] + (bot[1] - top[1]) * f)
        b = int(top[2] + (bot[2] - top[2]) * f)
        for x in range(w):
            px[x, y] = (r, g, b)
    return img


def render_visibility_png(
    *, tinggi_bulan, elongasi, azimuth_bulan=0.0, azimuth_matahari=0.0,
    umur_jam=None, iluminasi=None, terlihat=False, lokasi="", tanggal="",
    site_label="", kriteria_alt_ok=None, kriteria_elong_ok=None,
    width=1000, height=640,
):
    """Buat diagram visibilitas hilal. Mengembalikan bytes PNG."""
    W, H = width, height
    img = _vgradient(W, H, BG_TOP, BG_BOT)
    d = ImageDraw.Draw(img, "RGBA")

    # Area grafik (langit)
    pad_l, pad_r = 80, 300
    pad_t, pad_b = 90, 90
    gx0, gy0 = pad_l, pad_t
    gx1, gy1 = W - pad_r, H - pad_b
    gw, gh = gx1 - gx0, gy1 - gy0
    horizon_y = gy1

    # grid altitude horizontal
    f_lbl = _font(15)
    f_small = _font(13)
    max_alt = 20.0
    for alt in (0, 5, 10, 15, 20):
        y = gy1 - (alt / max_alt) * gh
        col = HORIZON if alt == 0 else GRID
        wdt = 3 if alt == 0 else 1
        d.line([(gx0, y), (gx1, y)], fill=col + ((220,) if alt == 0 else (160,)), width=wdt)
        d.text((gx0 - 44, y - 9), f"{alt}\u00b0", font=f_lbl, fill=TEXT_DIM)

    # label sumbu
    d.text((gx0 - 44, pad_t - 34), "Alt", font=f_small, fill=TEXT_DIM)
    d.text((gx1 + 8, horizon_y - 8), "Horizon", font=f_small, fill=HORIZON)

    # posisi horizontal: sebar azimuth bulan relatif terhadap matahari (-x..+x)
    # skala: 1 derajat elongasi -> ~ (gw/ (elongasi*2.4 + 6)) px
    span = max(12.0, abs(elongasi) * 3.0)
    sun_x = gx0 + gw * 0.5 - (abs(elongasi) / span) * gw * 0.5 if elongasi else gx0 + gw * 0.5
    # lebih sederhana: matahari di 50%, bulan sejauh elongasi
    sun_x = gx0 + gw * 0.5
    moon_x = sun_x + (elongasi / span) * gw * 0.5
    moon_x = max(gx0 + 20, min(gx1 - 20, moon_x))

    def alt_to_y(alt):
        return gy1 - max(-2, min(max_alt, alt)) / max_alt * gh

    # matahari
    sy = alt_to_y(0.0)
    d.ellipse([sun_x - 34, sy - 34, sun_x + 34, sy + 34], fill=SUN_GLOW)
    d.ellipse([sun_x - 20, sy - 20, sun_x + 20, sy + 20], fill=SUN)
    d.text((sun_x - 24, sy + 26), "Matahari", font=f_small, fill=SUN)

    # bulan
    my = alt_to_y(tinggi_bulan)
    r = 22
    d.ellipse([moon_x - r, my - r, moon_x + r, my + r], fill=MOON)
    # sabit: potong dengan lingkaran gelap bergeser
    d.ellipse([moon_x - r + 10, my - r - 4, moon_x + r + 10, my + r - 4], fill=BG_TOP)
    d.text((moon_x - 16, my - r - 22), "Bulan", font=f_small, fill=TEXT)

    # garis hubung elongasi
    d.line([(sun_x, sy), (moon_x, my)], fill=WHITE + (90,), width=1)
    midx, midy = (sun_x + moon_x) / 2, (sy + my) / 2
    d.text((midx + 4, midy - 18), f"{abs(elongasi):.2f}\u00b0", font=f_lbl, fill=TEXT)

    # banner status kanan
    bx0, by0 = gx1 + 24, pad_t
    bx1 = W - 24
    d.rounded_rectangle([bx0, by0, bx1, by0 + 64], radius=14,
                        fill=(90, 200, 140, 40) if terlihat else (210, 90, 105, 40))
    stat_col = OK if terlihat else NO
    d.text((bx0 + 16, by0 + 10), "STATUS", font=f_small, fill=TEXT_DIM)
    d.text((bx0 + 16, by0 + 30), "Terlihat" if terlihat else "Tidak terlihat",
           font=_font(19, bold=True), fill=stat_col)

    # detail metrik
    f_k = _font(13, bold=True)
    f_v = _font(16, bold=True)
    rows = [
        ("Tinggi bulan", f"{tinggi_bulan:.2f}\u00b0", kriteria_alt_ok),
        ("Elongasi", f"{abs(elongasi):.2f}\u00b0", kriteria_elong_ok),
        ("Umur bulan", f"{umur_jam:.1f} j" if umur_jam is not None else "-", None),
        ("Iluminasi", f"{iluminasi:.2f}%" if iluminasi is not None else "-", None),
    ]
    ry = by0 + 92
    for label, val, okflag in rows:
        d.text((bx0, ry), label, font=f_k, fill=TEXT_DIM)
        col = TEXT
        if okflag is True:
            col = OK
        elif okflag is False:
            col = NO
        d.text((bx0, ry + 18), val, font=f_v, fill=col)
        ry += 58

    # header
    d.text((40, 28), "Diagram Visibilitas Hilal", font=_font(24, bold=True), fill=TEXT)
    sub = "  ".join([s for s in [site_label, tanggal, lokasi] if s])
    if sub:
        d.text((40, 60), sub, font=f_small, fill=TEXT_DIM)

    # footer kriteria
    d.text((40, H - 46),
           "Kriteria Neo MABIMS: tinggi \u2265 3\u00b0  \u2022  elongasi \u2265 6,4\u00b0",
           font=f_small, fill=TEXT_DIM)
    d.text((40, H - 26), "Hisab Skyfield (DE440s) \u2014 bukan hasil rukyat",
           font=f_small, fill=TEXT_DIM)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
