"""Generate a modern mosque logo for Masjid ku (PWA + desktop).
Draw once at high resolution, then downscale for crisp results at all sizes.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = r"F:\DKM MASJID ATTAUBAH\project-app\project-1\static\icons"
os.makedirs(OUT, exist_ok=True)

EM1 = (4, 47, 36)       # deep emerald
EM2 = (7, 61, 46)       # emerald
EM3 = (10, 80, 60)      # emerald lighter
GOLD = (212, 175, 55)
GOLD_DK = (176, 141, 38)
GOLD_LT = (243, 231, 196)

M = 1024  # master size


def radial_bg(size):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2.0
    rmax = size * 0.72
    r = np.clip(np.hypot(xx - cx, yy - cy) / rmax, 0, 1)[..., None]
    c2 = np.array(EM2, np.float32)
    c1 = np.array(EM1, np.float32)
    arr = (c2 + (c1 - c2) * r).astype(np.uint8)
    alpha = np.full((size, size, 1), 255, np.uint8)
    return Image.fromarray(np.concatenate([arr, alpha], 2), "RGBA")


def rounded_mask(size, radius):
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return m


def draw_master():
    s = M
    img = radial_bg(s)
    cx = s / 2

    # soft gold glow top-center
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gr = int(s * 0.30)
    for i in range(gr, 0, -3):
        a = int(30 * (1 - i / gr))
        gd.ellipse([cx - i, -i * 0.5, cx + i, i * 1.5], fill=(GOLD[0], GOLD[1], GOLD[2], a))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img, "RGBA")

    # ---- crescent (top right) ----
    mr = int(s * 0.085)
    mx, my = int(s * 0.80), int(s * 0.19)
    crescent = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    crmask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(crmask).ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=255)
    ImageDraw.Draw(crmask).ellipse([mx - mr + int(mr * 0.42), my - mr, mx + mr + int(mr * 0.42), my + mr], fill=0)
    cd = ImageDraw.Draw(crescent, "RGBA")
    cd.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=GOLD)
    crescent.putalpha(crmask)
    img = Image.alpha_composite(img, crescent)
    d = ImageDraw.Draw(img, "RGBA")

    # ---- base building ----
    base_w = int(s * 0.74)
    bx0 = int(cx - base_w / 2)
    bx1 = int(cx + base_w / 2)
    by0 = int(s * 0.70)
    by1 = int(s * 0.90)
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=int(s * 0.03), fill=EM2)
    d.rectangle([bx0, by0, bx1, by0 + int(s * 0.012)], fill=EM3)
    d.rectangle([bx0, by1 - int(s * 0.02), bx1, by1], fill=GOLD)

    # arched windows row
    win_w = int(s * 0.032)
    win_h = int(s * 0.06)
    for i in (-2, -1, 0, 1, 2):
        wx = int(cx + i * base_w * 0.15)
        wy = by0 + int((by1 - by0) * 0.32)
        d.rounded_rectangle([wx - win_w, wy, wx + win_w, wy + win_h],
                            radius=win_w, fill=GOLD_LT)

    # ---- central dome ----
    dome_r = int(s * 0.155)
    dome_cy = int(s * 0.585)
    d.ellipse([cx - dome_r, dome_cy - dome_r, cx + dome_r, dome_cy + dome_r], fill=EM3)
    d.arc([cx - dome_r, dome_cy - dome_r, cx + dome_r, dome_cy + dome_r], 180, 360, fill=GOLD, width=int(s * 0.006))
    # base line of dome
    d.rectangle([cx - dome_r, dome_cy + int(dome_r * 0.55), cx + dome_r, dome_cy + int(dome_r * 0.62)], fill=GOLD)
    # golden cap
    cap_r = int(dome_r * 0.34)
    d.ellipse([cx - cap_r, dome_cy - dome_r - cap_r, cx + cap_r, dome_cy - dome_r + cap_r], fill=GOLD)
    # spire
    sp_y = dome_cy - dome_r - cap_r
    d.line([(cx, sp_y - int(s * 0.05)), (cx, sp_y)], fill=GOLD, width=int(s * 0.006))
    d.ellipse([cx - int(s * 0.012), sp_y - int(s * 0.05) - int(s * 0.012),
               cx + int(s * 0.012), sp_y - int(s * 0.05) + int(s * 0.012)], fill=GOLD)

    # ---- minarets ----
    for side in (-1, 1):
        mx2 = int(cx + side * s * 0.30)
        mw = int(s * 0.028)
        mtop = int(s * 0.40)
        mbot = by0 + int(s * 0.02)
        d.rectangle([mx2 - mw, mtop, mx2 + mw, mbot], fill=EM2)
        d.line([(mx2 - mw, mtop), (mx2 - mw, mbot)], fill=GOLD, width=int(s * 0.003))
        d.line([(mx2 + mw, mtop), (mx2 + mw, mbot)], fill=GOLD, width=int(s * 0.003))
        # balcony
        d.rectangle([mx2 - mw - int(s * 0.012), mtop + int(s * 0.10),
                     mx2 + mw + int(s * 0.012), mtop + int(s * 0.10) + int(s * 0.014)], fill=GOLD)
        # onion cap
        cap = int(mw * 1.6)
        d.ellipse([mx2 - cap, mtop - cap, mx2 + cap, mtop + cap * 0.5], fill=GOLD)
        # spire
        d.line([(mx2, mtop - cap - int(s * 0.035)), (mx2, mtop - cap)], fill=GOLD, width=int(s * 0.005))
        d.ellipse([mx2 - int(s * 0.01), mtop - cap - int(s * 0.035) - int(s * 0.01),
                   mx2 + int(s * 0.01), mtop - cap - int(s * 0.035) + int(s * 0.01)], fill=GOLD)

    # ---- gold ring accent ----
    br = int(s * 0.455)
    d.ellipse([cx - br, cx - br, cx + br, cx + br], outline=(GOLD[0], GOLD[1], GOLD[2], 60), width=int(s * 0.004))

    # rounded corners
    img.putalpha(rounded_mask(s, int(s * 0.23)))
    return img


master = draw_master()
master.save(os.path.join(OUT, "logo-master.png"), "PNG", optimize=True)

sizes = [16, 32, 48, 64, 128, 192, 256, 384, 512]
for sz in sizes:
    im = master.resize((sz, sz), Image.LANCZOS)
    im.save(os.path.join(OUT, f"icon-{sz}.png"), "PNG", optimize=True)

# Favicon (multi-res ICO)
master.resize((256, 256), Image.LANCZOS).save(
    os.path.join(OUT, "favicon.ico"), format="ICO",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64)]
)

print("Generated:", ", ".join(f"icon-{z}.png" for z in sizes), "+ favicon.ico + logo-master.png")
