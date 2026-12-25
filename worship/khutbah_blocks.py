"""Utilitas blok naskah (Khutbah & Kajian): Arab + Indonesia + ayat.

Format blok disimpan sebagai list of dict di isi_blok:
  {"t": "h", "text": "..."}                        Judul bagian
  {"t": "ar", "text": "..."}                       Teks Arab (font Amiri, RTL)
  {"t": "id", "text": "..."}                       Teks Indonesia
  {"t": "ayat", "ar": "...", "id": "...", "ref": "..."}  Ayat + terjemah + referensi
Blok lama bertipe "sep" (pemisah) diabaikan.
"""
import re

VALID_TYPES = ("h", "ar", "id", "ayat")


def esc_text(value):
    return str(value or "").strip()


def normalize_blocks(raw):
    """Bersihkan dan filter blok dari input pengguna/DB.

    Menerima alias tipe dari editor Kajian: "arab" -> "ar".
    """
    out = []
    if not isinstance(raw, list):
        return out
    for b in raw:
        if not isinstance(b, dict):
            continue
        t = b.get("t")
        if t == "arab":
            t = "ar"
        if t not in VALID_TYPES:
            continue
        if t == "ayat":
            ar, terjemah, ref = esc_text(b.get("ar")), esc_text(b.get("id")), esc_text(b.get("ref"))
            if not (ar or terjemah or ref):
                continue
            out.append({"t": "ayat", "ar": ar, "id": terjemah, "ref": ref})
        else:
            text = esc_text(b.get("text"))
            if text:
                out.append({"t": t, "text": text})
    return out


def blocks_from_legacy(isi_arab, isi_indonesia):
    """Konversi data lama (dua textarea terpisah) menjadi daftar blok."""
    blocks = []
    for para in (isi_arab or "").split("\n\n"):
        para = para.strip()
        if para:
            blocks.append({"t": "ar", "text": para})
    for para in (isi_indonesia or "").split("\n\n"):
        para = para.strip()
        if para:
            blocks.append({"t": "id", "text": para})
    return blocks


def plain_text(blocks):
    parts = []
    for b in blocks or []:
        if b["t"] == "ayat":
            parts.append(b.get("ar", ""))
            parts.append(b.get("id", ""))
            parts.append(b.get("ref", ""))
        else:
            parts.append(b.get("text", ""))
    return " ".join(parts)


def baca_menit(blocks):
    words = len(re.findall(r"\S+", plain_text(blocks)))
    return max(1, round(words / 200 + 0.4))


def excerpt_ar(blocks):
    for b in blocks or []:
        if b["t"] == "ar" and b.get("text"):
            return " ".join(b["text"].split())
    for b in blocks or []:
        if b["t"] == "ayat" and b.get("ar"):
            return " ".join(b["ar"].split())
    return ""


def excerpt_id(blocks, limit=220):
    text = ""
    for b in blocks or []:
        if b["t"] == "id" and b.get("text"):
            text = b["text"]
            break
        if b["t"] == "ayat" and b.get("id"):
            text = b["id"]
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    sp = cut.rfind(" ")
    return (cut[:sp] if sp > 80 else cut).rstrip(".,; ") + " \u2026"


def sections(blocks):
    return [b["text"] for b in blocks or [] if b["t"] == "h"]
