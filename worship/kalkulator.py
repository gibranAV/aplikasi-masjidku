"""Mesin perhitungan menu Kalkulator Ibadah (Zakat & Waris).

Zakat
  Nisab memakai rata-rata harga emas 24k 3 bulan kalender sebelumnya (tanpa SK):
    harga_acuan   = rata-rata harga emas harian pada 3 bulan sebelum bulan berjalan
    nisab_tahunan = ceil(harga_acuan x 85 gram)
    nisab_bulanan = ceil(nisab_tahunan / 12)
    kadar         = 2,5 %

Waris
  Simulasi faraidh sesuai prd-kalkulator-waris.md.
"""
import math
from datetime import date, datetime, time, timedelta
from fractions import Fraction


def rupiah(nilai):
    return "Rp " + f"{int(round(nilai)):,}".replace(",", ".")


def num(v):
    try:
        return float(str(v).replace(".", "").replace(",", "").strip() or 0)
    except (TypeError, ValueError):
        return 0.0


WARIS_FIELDS = [
    ("Pasangan", [("suami", "Suami"), ("istri", "Istri (jumlah)")]),
    ("Keturunan", [("putra", "Anak laki-laki"), ("putri", "Anak perempuan"),
                   ("cucuLk", "Cucu laki dari anak laki"), ("cucuPr", "Cucu perempuan dari anak laki")]),
    ("Orang Tua & Leluhur", [("bapak", "Bapak"), ("ibu", "Ibu"), ("kakek", "Kakek (bapak dari bapak)"),
                              ("nenekB", "Nenek (ibu dari bapak)"), ("nenekI", "Nenek (ibu dari ibu)"),
                              ("nenekK", "Nenek (ibu dari kakek)")]),
    ("Saudara", [("saudaraK", "Saudara kandung"), ("saudariK", "Saudari kandung"),
                 ("saudaraB", "Saudara sebapak"), ("saudariB", "Saudari sebapak"),
                 ("saudaraI", "Saudara seibu"), ("saudariI", "Saudari seibu")]),
    ("Kerabat Jauh", [("putraSK", "Putra saudara kandung"), ("putraSB", "Putra saudara sebapak"),
                      ("pamanK", "Paman kandung"), ("pamanB", "Paman sebapak"),
                      ("putraPK", "Putra paman kandung"), ("putraPB", "Putra paman sebapak"),
                      ("pria", "Pria yang memerdekakan budak"), ("wanita", "Wanita yang memerdekakan budak")]),
]
ALL_HEIRS = {k: label for _, items in WARIS_FIELDS for k, label in items}


# ------------------------------- Zakat ---------------------------------

NISAB_EMAS_GRAM = 85
KADAR_ZAKAT = 0.025


def periode_tiga_bulan_sebelumnya(today=None):
    """Rentang 3 bulan kalender sebelum bulan berjalan: (awal, akhir).

    Contoh: today = 23 Des 2026 -> 1 Sep 2026 s.d. 30 Nov 2026.
    """
    today = today or date.today()
    akhir = date(today.year, today.month, 1) - timedelta(days=1)
    mulai = (akhir.replace(day=1) - timedelta(days=1)).replace(day=1)
    mulai = (mulai.replace(day=1) - timedelta(days=1)).replace(day=1)
    return mulai, akhir


def ringkasan_emas(pasangan_harga, awal, akhir):
    """pasangan_harga: iterable harga per gram (int/float). Kembalikan ringkasan statistik."""
    vals = [float(v) for v in pasangan_harga if v is not None]
    if not vals:
        return None
    return {
        "awal": awal, "akhir": akhir, "n_sampel": len(vals),
        "rata_harga": sum(vals) / len(vals), "min_harga": min(vals), "max_harga": max(vals),
    }


def nisab_dari_emas(ringkasan, gram=NISAB_EMAS_GRAM):
    """Konversi ringkasan harga emas -> nisab tahunan & bulanan (tanpa SK)."""
    if not ringkasan:
        return None
    harga = int(round(ringkasan["rata_harga"]))
    tahunan = int(math.ceil(ringkasan["rata_harga"] * gram))
    return {
        "harga_emas_gram": harga,
        "nisab_emas_gram": gram,
        "nisab_tahunan": tahunan,
        "nisab_bulanan": int(math.ceil(tahunan / 12)),
        "rata_harga": harga,
        "min_harga": int(round(ringkasan["min_harga"])),
        "max_harga": int(round(ringkasan["max_harga"])),
        "n_sampel": ringkasan["n_sampel"],
        "awal": ringkasan["awal"], "akhir": ringkasan["akhir"],
    }


def sparkline_svg(values, w=520, h=110):
    """SVG polyline sederhana (tanpa dependensi)."""
    vals = [float(v) for v in values]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    n = len(vals)
    pts = []
    for i, v in enumerate(vals):
        x = round(i * (w - 8) / (n - 1) + 4, 1)
        y = round(h - 10 - ((v - lo) / span) * (h - 24), 1)
        pts.append("%s,%s" % (x, y))
    area = ("4,%d " % (h - 6)) + " ".join(pts) + (" %d,%d" % (w - 4, h - 6))
    return (
        '<svg viewBox="0 0 %d %d" preserveAspectRatio="none" class="kl-spark" aria-hidden="true">'
        '<defs><linearGradient id="kl-sg" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#D4AF37" stop-opacity=".35"/>'
        '<stop offset="1" stop-color="#D4AF37" stop-opacity="0"/></linearGradient></defs>'
        '<polygon points="%s" fill="url(#kl-sg)"/>'
        '<polyline points="%s" fill="none" stroke="#b08a1e" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
        "</svg>"
    ) % (w, h, area, " ".join(pts))


def hitung_zakat(jenis, data, nisab):
    """Hitung zakat untuk semua jenis.

    jenis: 'penghasilan' | 'perusahaan_jasa' | 'perusahaan_dagang' | 'perdagangan' | 'emas'
    nisab: dict hasil nisab_dari_emas()
    data : dict berisi field sesuai jenis (gaji, lain, bruto, aktiva, pasiva, aset, laba, gram, harga)
    """
    kadar = KADAR_ZAKAT
    if jenis == "penghasilan":
        total = float(data.get("gaji", 0)) + float(data.get("lain", 0))
        basis, batas = total, nisab["nisab_bulanan"]
        wajib = total >= batas
        return {"jenis": jenis, "dasar": total, "nisab": batas, "wajib": wajib,
                "zakat": int(math.ceil(total * kadar)) if wajib else 0}
    if jenis == "perusahaan_jasa":
        bruto = float(data.get("bruto", 0))
        basis, batas = bruto, nisab["nisab_tahunan"]
        wajib = bruto >= batas
        return {"jenis": jenis, "dasar": bruto, "nisab": batas, "wajib": wajib,
                "zakat": int(math.ceil(bruto * kadar)) if wajib else 0}
    if jenis == "perusahaan_dagang":
        jumlah = max(0.0, float(data.get("aktiva", 0)) - float(data.get("pasiva", 0)))
        batas = nisab["nisab_tahunan"]
        wajib = jumlah >= batas
        return {"jenis": jenis, "dasar": jumlah, "nisab": batas, "wajib": wajib,
                "zakat": int(math.ceil(jumlah * kadar)) if wajib else 0}
    if jenis == "perdagangan":
        jumlah = float(data.get("aset", 0)) + float(data.get("laba", 0))
        batas = nisab["nisab_tahunan"]
        wajib = jumlah >= batas
        return {"jenis": jenis, "dasar": jumlah, "nisab": batas, "wajib": wajib,
                "zakat": int(math.ceil(jumlah * kadar)) if wajib else 0}
    if jenis == "emas":
        gram = float(data.get("gram", 0))
        harga = float(data.get("harga", 0))
        nilai = gram * harga
        batas_gram = nisab["nisab_emas_gram"]
        wajib = gram >= batas_gram
        return {"jenis": jenis, "dasar": gram, "nilai": nilai, "nisab_gram": batas_gram, "wajib": wajib,
                "zakat": int(math.ceil(nilai * kadar)) if wajib else 0}
    raise ValueError("Jenis zakat tidak dikenal: %s" % jenis)


# ------------------------------- Waris ---------------------------------

def hitung_waris(harta, hak, counts):
    """Eksekusi faraidh ringkas untuk simulasi faraidh.

    harta: total tarikah; hak: list 4 potongan; counts: dict jumlah ahli waris.
    Return dict: base, rows[{key,label,share,amount,note,status}], aul, sisa, errors.
    """
    errors = []
    if harta <= 0:
        errors.append("Tarikah wajib diisi dan harus lebih dari 0.")
    wasiat = hak[3] if len(hak) > 3 else 0
    if harta > 0 and wasiat > harta / 3:
        errors.append("Wasiat tidak boleh lebih dari 1/3 tarikah.")
    base = harta - sum(hak)
    if harta > 0 and not errors and base <= 0:
        errors.append("Harta Irst ≤ 0. Perhitungan tidak dapat dilanjutkan.")
    if not any(counts.get(k, 0) > 0 for k in counts):
        errors.append("Masukkan minimal satu ahli waris.")

    c = {k: int(counts.get(k, 0) or 0) for k in ALL_HEIRS}
    if c["bapak"] > 1 or c["ibu"] > 1 or c["suami"] > 1 or c["kakek"] > 1 or c["nenekB"] > 1 or c["nenekI"] > 1 or c["nenekK"] > 1:
        errors.append("Bapak/Ibu/Suami/Kakek/Nenek masing-masing hanya boleh 1.")
    if c["istri"] > 4:
        errors.append("Jumlah istri tidak boleh lebih dari 4.")
    if c["suami"] > 0 and c["istri"] > 0:
        errors.append("Suami dan istri tidak boleh diisi bersamaan.")
    if errors:
        return {"errors": errors}

    furu = c["putra"] > 0 or c["putri"] > 0
    furu_cucu = furu or c["cucuLk"] > 0 or c["cucuPr"] > 0
    saudara_total = c["saudaraK"] + c["saudariK"] + c["saudaraB"] + c["saudariB"] + c["saudaraI"] + c["saudariI"]
    shares = {}        # key -> Fraction (per orang)
    notes = {}         # key -> label
    blocked = {}       # key -> alasan
    residue_recipients = []  # kunci yang menerima sisa (ashabah), pola bobot

    def set_share(key, frac, label):
        shares[key] = frac
        notes[key] = label

    # --- Ashabul furudh ---
    if c["suami"]:
        f = Fraction(1, 2) if not furu_cucu else Fraction(1, 4)
        set_share("suami", f, "1/2" if not furu_cucu else "1/4")
    if c["istri"]:
        f = Fraction(1, 4) if not furu_cucu else Fraction(1, 8)
        set_share("istri", f / c["istri"], ("1/4" if not furu_cucu else "1/8") + " dibagi %d" % c["istri"])

    umariyatain = bool(c["ibu"] and c["bapak"] and not furu_cucu and (c["suami"] or c["istri"]))
    if c["ibu"]:
        if furu_cucu or saudara_total >= 2:
            set_share("ibu", Fraction(1, 6), "1/6")
        elif umariyatain:
            if c["suami"]:
                set_share("ibu", Fraction(1, 6), "1/6 (1/3 dari sisa)")
            else:
                set_share("ibu", Fraction(1, 4), "1/4 (1/3 dari sisa)")
        else:
            set_share("ibu", Fraction(1, 3), "1/3")

    # Nenek
    if not c["ibu"]:
        if c["nenekB"] and c["nenekI"]:
            set_share("nenekB", Fraction(1, 12), "1/6 dibagi 2")
            set_share("nenekI", Fraction(1, 12), "1/6 dibagi 2")
            if c["nenekK"]:
                blocked["nenekK"] = "dihalangi Nenek (ibu dari bapak) & Nenek (ibu dari ibu)"
        elif c["nenekB"]:
            set_share("nenekB", Fraction(1, 6), "1/6")
            if c["nenekK"]:
                blocked["nenekK"] = "dihalangi Nenek (ibu dari bapak)"
        elif c["nenekI"]:
            set_share("nenekI", Fraction(1, 6), "1/6")
            if c["nenekK"]:
                blocked["nenekK"] = "dihalangi Nenek (ibu dari ibu)"
        elif c["nenekK"]:
            set_share("nenekK", Fraction(1, 6), "1/6")

    # Bapak & kakek
    if c["bapak"]:
        if c["putra"] > 0 or c["cucuLk"] > 0:
            set_share("bapak", Fraction(1, 6), "1/6")
        elif c["putri"] > 0 or c["cucuPr"] > 0:
            residue_recipients.append(("bapak", c["bapak"]))
            shares.setdefault("bapak", Fraction(1, 6))
            notes["bapak"] = "1/6 + sisa"
        else:
            residue_recipients.append(("bapak", c["bapak"]))
            notes["bapak"] = "sisa"
        for k in ("kakek",):
            if c[k]:
                blocked[k] = "dihalangi oleh Bapak"
    elif c["kakek"]:
        if c["putra"] > 0 or c["cucuLk"] > 0:
            set_share("kakek", Fraction(1, 6), "1/6")
        elif c["putri"] > 0 or c["cucuPr"] > 0:
            residue_recipients.append(("kakek", c["kakek"]))
            shares.setdefault("kakek", Fraction(1, 6))
            notes["kakek"] = "1/6 + sisa"
        else:
            residue_recipients.append(("kakek", c["kakek"]))
            notes["kakek"] = "sisa"

    # --- Anak ---
    if c["putra"] > 0 or c["putri"] > 0:
        for k in ("cucuLk", "cucuPr"):
            if c[k]:
                blocked[k] = "dihalangi oleh Anak"
        if c["putra"] > 0:
            residue_recipients.append(("anak", 0))
            set_share("putra", Fraction(0), "sisa (2:1)")
            if c["putri"]:
                set_share("putri", Fraction(0), "sisa (2:1)")
        else:
            if c["putri"] == 1:
                set_share("putri", Fraction(1, 2), "1/2")
            elif c["putri"] > 1:
                set_share("putri", Fraction(2, 3) / c["putri"], "2/3 dibagi %d" % c["putri"])
    elif c["cucuLk"] > 0 or c["cucuPr"] > 0:
        if c["cucuLk"] > 0:
            residue_recipients.append(("cucu", 0))
            set_share("cucuLk", Fraction(0), "sisa (2:1)")
            if c["cucuPr"]:
                set_share("cucuPr", Fraction(0), "sisa (2:1)")
        else:
            if c["cucuPr"] == 1:
                set_share("cucuPr", Fraction(1, 2), "1/2")
            elif c["cucuPr"] > 1:
                set_share("cucuPr", Fraction(2, 3) / c["cucuPr"], "2/3 dibagi %d" % c["cucuPr"])

    children_block = furu or (c["cucuLk"] > 0 or c["cucuPr"] > 0)
    parent_block = c["bapak"] > 0 or (not c["bapak"] and c["kakek"] > 0)
    # --- Saudara ---
    if not children_block and not parent_block:
        if c["saudaraI"] or c["saudariI"]:
            n = c["saudaraI"] + c["saudariI"]
            if n == 1:
                key = "saudaraI" if c["saudaraI"] else "saudariI"
                set_share(key, Fraction(1, 6), "1/6")
            else:
                f = Fraction(1, 3) / n
                for key in ("saudaraI", "saudariI"):
                    if c[key]:
                        set_share(key, f, "1/3 dibagi %d" % n)
        if c["saudaraK"] or c["saudariK"]:
            if c["saudaraK"]:
                residue_recipients.append(("saudaraK", 0))
                set_share("saudaraK", Fraction(0), "sisa (2:1)")
                if c["saudariK"]:
                    set_share("saudariK", Fraction(0), "sisa (2:1)")
            else:
                if c["saudariK"] == 1:
                    set_share("saudariK", Fraction(1, 2), "1/2")
                elif c["saudariK"] > 1:
                    set_share("saudariK", Fraction(2, 3) / c["saudariK"], "2/3 dibagi %d" % c["saudariK"])
            for k in ("saudaraB", "saudariB"):
                if c[k]:
                    blocked[k] = "dihalangi oleh Saudara Kandung"
        elif c["saudaraB"] or c["saudariB"]:
            if c["saudaraB"]:
                residue_recipients.append(("saudaraB", 0))
                set_share("saudaraB", Fraction(0), "sisa (2:1)")
                if c["saudariB"]:
                    set_share("saudariB", Fraction(0), "sisa (2:1)")
            else:
                if c["saudariB"] == 1:
                    set_share("saudariB", Fraction(1, 2), "1/2")
                elif c["saudariB"] > 1:
                    set_share("saudariB", Fraction(2, 3) / c["saudariB"], "2/3 dibagi %d" % c["saudariB"])
    else:
        for k in ("saudaraK", "saudariK", "saudaraB", "saudariB"):
            if c[k]:
                blocked[k] = "dihalangi oleh Bapak/Kakek" if parent_block else "dihalangi oleh Anak/Cucu"
        for k in ("saudaraI", "saudariI"):
            if c[k]:
                blocked[k] = "dihalangi oleh Bapak/Kakek" if parent_block else "dihalangi oleh Anak/Cucu"

    # --- Kerabat jauh (ashabah) ---
    if not residue_recipients:
        for key in ("putraSK", "putraSB", "pamanK", "pamanB", "putraPK", "putraPB", "pria", "wanita"):
            if c[key]:
                residue_recipients.append((key, 0))
                set_share(key, Fraction(0), "sisa")
                break
    # Hijab kerabat jauh
    closer_order = ["putraSK", "putraSB", "pamanK", "pamanB", "putraPK", "putraPB"]
    taken = {k for k, _ in residue_recipients}
    for i, key in enumerate(closer_order):
        if c[key] and key not in taken:
            for other in closer_order[:i]:
                if c[other]:
                    blocked[key] = "dihalangi oleh " + ALL_HEIRS[other]
                    break

    # --- Hitung total saham tetap & sisa ---
    total_fixed = Fraction(0)
    for key, frac in shares.items():
        total_fixed += frac * c[key]

    aul = total_fixed > 1
    scaled = {}
    if aul:
        for key, frac in shares.items():
            scaled[key] = frac / total_fixed
        shares = scaled
        residue_recipients = []
        total_fixed = Fraction(1)

    residue = max(Fraction(0), Fraction(1) - total_fixed)
    # distribusi sisa ke ashabah
    if residue_recipients and residue > 0:
        recipient = residue_recipients[0][0]
        if recipient == "anak":
            nL, nP = c["putra"], c["putri"]
            total_bagian = 2 * nL + nP
            if total_bagian:
                unit = residue / total_bagian
                if nL:
                    shares["putra"] = 2 * unit
                if nP:
                    shares["putri"] = unit
                notes["putra"] = "sisa (2:1)"
                notes["putri"] = "sisa (2:1)"
        elif recipient == "cucu":
            nL, nP = c["cucuLk"], c["cucuPr"]
            total_bagian = 2 * nL + nP
            if total_bagian:
                unit = residue / total_bagian
                if nL:
                    shares["cucuLk"] = 2 * unit
                if nP:
                    shares["cucuPr"] = unit
                notes["cucuLk"] = "sisa (2:1)"
                notes["cucuPr"] = "sisa (2:1)"
        elif recipient == "saudaraK":
            nL, nP = c["saudaraK"], c["saudariK"]
            total_bagian = 2 * nL + nP
            if total_bagian:
                unit = residue / total_bagian
                if nL:
                    shares["saudaraK"] = 2 * unit
                if nP:
                    shares["saudariK"] = unit
                notes["saudaraK"] = "sisa (2:1)"
                notes["saudariK"] = "sisa (2:1)"
        elif recipient == "saudaraB":
            nL, nP = c["saudaraB"], c["saudariB"]
            total_bagian = 2 * nL + nP
            if total_bagian:
                unit = residue / total_bagian
                if nL:
                    shares["saudaraB"] = 2 * unit
                if nP:
                    shares["saudariB"] = unit
                notes["saudaraB"] = "sisa (2:1)"
                notes["saudariB"] = "sisa (2:1)"
        elif recipient in ("bapak", "kakek"):
            key = recipient
            base_share = shares.get(key, Fraction(0))
            shares[key] = base_share + residue / c[key]
            notes[key] = "1/6 + sisa" if base_share else "sisa"
        elif recipient in ("putraSK", "putraSB", "pamanK", "pamanB", "putraPK", "putraPB", "pria", "wanita"):
            key = recipient
            shares[key] = shares.get(key, Fraction(0)) + residue / c[key]
            notes[key] = "sisa"
        residue = Fraction(0)

    # --- Susun output ---
    rows = []
    total_amount = 0
    # urutan tampilan
    order = ["suami", "istri", "putra", "putri", "cucuLk", "cucuPr", "bapak", "ibu", "kakek", "nenekB", "nenekI", "nenekK",
             "saudaraK", "saudariK", "saudaraB", "saudariB", "saudaraI", "saudariI",
             "putraSK", "putraSB", "pamanK", "pamanB", "putraPK", "putraPB", "pria", "wanita"]
    for key in order:
        n = c[key]
        if not n:
            continue
        if key in blocked:
            rows.append({"label": ALL_HEIRS[key], "jumlah": n, "share": "0", "amount": 0, "total": 0,
                         "note": blocked[key], "blocked": True})
            continue
        frac = shares.get(key, Fraction(0))
        jumlah = n if key not in ("bapak", "ibu", "kakek", "nenekB", "nenekI", "nenekK", "suami") else n
        amount_each = int(base * frac) if frac else 0
        total_amount += amount_each * jumlah
        rows.append({"label": ALL_HEIRS[key], "jumlah": n, "share": notes.get(key, "sisa" if frac else "0"),
                     "amount": amount_each, "total": amount_each * jumlah,
                     "note": 'sisa' if frac == 0 else "", "blocked": False})
    sisa = int(base) - total_amount
    return {
        "errors": [], "base": base, "rows": rows, "aul": aul, "sisa": max(0, sisa),
        "total_saham": float(total_fixed),
    }


def nisab_aktif(today=None, gram=NISAB_EMAS_GRAM):
    """Nisab berdasarkan rata-rata harga emas 3 bulan kalender sebelumnya.

    Mengambil HargaEmasHarian pada rentang periode_tiga_bulan_sebelumnya().
    Bila rentang kosong, fallback ke 90 data terakhir sebelum akhir rentang (atau sebelum hari ini).
    Return dict nisab + series, atau None bila belum ada data harga emas.
    """
    from .models import HargaEmasHarian

    today = today or date.today()
    awal, akhir = periode_tiga_bulan_sebelumnya(today)
    rows = list(HargaEmasHarian.objects.filter(tanggal__gte=awal, tanggal__lte=akhir).order_by("tanggal"))
    fallback = False
    if not rows:
        rows = list(HargaEmasHarian.objects.filter(tanggal__lte=akhir).order_by("-tanggal")[:90])[::-1]
        fallback = True
    if not rows:
        rows = list(HargaEmasHarian.objects.filter(tanggal__lte=today).order_by("-tanggal")[:90])[::-1]
        fallback = True
    if not rows:
        return None
    ring = ringkasan_emas([r.harga_per_gram for r in rows], rows[0].tanggal, rows[-1].tanggal)
    nisab = nisab_dari_emas(ring, gram)
    nisab["series"] = [r.harga_per_gram for r in rows]
    nisab["tanggal_series"] = [r.tanggal for r in rows]
    nisab["awal"] = rows[0].tanggal
    nisab["akhir"] = rows[-1].tanggal
    nisab["sumber"] = rows[-1].sumber or "Harga emas 24k harian"
    nisab["fallback"] = fallback
    return nisab
