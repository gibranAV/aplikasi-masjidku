"""Generator diagram visibilitas hilal (PNG) bergaya terang.

Desain: panel langit terang, garis horizon tegas, posisi matahari (di horizon)
dan bulan sesuai altitude & pemisahan elongasi, plus anotasi kriteria.
Tidak meniru tampilan mabim.dev.
"""

from __future__ import annotations

import io
import math

from PIL import Image, ImageDraw, ImageFont

# Palet terang (selaras desain Scientific)
BG_TOP = (250, 252, 250)
BG_BOT = (226, 239, 232)
HORIZON = (11, 90, 69)
GRID = (150, 176, 163)
SUN = (180, 83, 9)
SUN_GLOW = (245, 158, 11, 70)
MOON = (11, 90, 69)
TEXT = (4, 47, 36)
TEXT_DIM = (108, 128, 118)
OK = (11, 107, 71)
NO = (159, 29, 29)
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
        d.line([(gx0, y), (gx1, y)], fill=col + ((230,) if alt == 0 else (120,)), width=wdt)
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
    # sabit: potong dengan lingkaran berlatar langit di ketinggian bulan
    shade_f = max(0.0, min(1.0, my / max(1, H - 1)))
    shade = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * shade_f) for i in range(3))
    d.ellipse([moon_x - r + 10, my - r - 4, moon_x + r + 10, my + r - 4], fill=shade)
    d.text((moon_x - 16, my - r - 22), "Bulan", font=f_small, fill=TEXT)

    # garis hubung elongasi
    d.line([(sun_x, sy), (moon_x, my)], fill=(11, 90, 69, 90), width=1)
    midx, midy = (sun_x + moon_x) / 2, (sy + my) / 2
    d.text((midx + 4, midy - 18), f"{abs(elongasi):.2f}\u00b0", font=f_lbl, fill=TEXT)

    # panel metrik kanan
    bx0, by0 = gx1 + 24, pad_t
    bx1 = W - 24

    f_k = _font(13, bold=True)
    f_v = _font(16, bold=True)
    rows = [
        ("Tinggi bulan", f"{tinggi_bulan:.2f}\u00b0", kriteria_alt_ok),
        ("Elongasi", f"{abs(elongasi):.2f}\u00b0", kriteria_elong_ok),
        ("Umur bulan", f"{umur_jam:.1f} j" if umur_jam is not None else "-", None),
        ("Iluminasi", f"{iluminasi:.2f}%" if iluminasi is not None else "-", None),
    ]
    panel_bottom = by0 + 92 + len(rows) * 58 + 4
    d.rounded_rectangle([bx0 - 14, by0 - 14, bx1 + 14, panel_bottom], radius=18,
                        fill=WHITE, outline=(227, 236, 230), width=1)

    # banner status
    d.rounded_rectangle([bx0, by0, bx1, by0 + 64], radius=14,
                        fill=(231, 245, 238) if terlihat else (253, 238, 241),
                        outline=(201, 232, 216) if terlihat else (246, 205, 213), width=1)
    stat_col = OK if terlihat else NO
    d.text((bx0 + 16, by0 + 10), "STATUS", font=f_small, fill=TEXT_DIM)
    d.text((bx0 + 16, by0 + 30), "Terlihat" if terlihat else "Tidak terlihat",
           font=_font(19, bold=True), fill=stat_col)

    # detail metrik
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
    d.text((40, H - 26), "Hisab astronomis \u2014 bukan hasil rukyat",
           font=f_small, fill=TEXT_DIM)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
