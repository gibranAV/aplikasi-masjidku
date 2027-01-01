"""Sinkronisasi harga emas 24k/gram dari API open-source Logam Mulia API.

Sumber default: https://github.com/iamutaki/logam-mulia-api (MIT, Cloudflare Workers)
Endpoint dipakai:
  {base}/api/prices/{sumber}                -> harga terkini
  {base}/api/prices/{sumber}/history?length=1000&weight=1&material=gold -> riwayat harian

Contoh pemakaian:
  manage.py sync_harga_emas                       # ambil harga terbaru (hari ini)
  manage.py sync_harga_emas --history             # impor seluruh riwayat + terkini
  manage.py sync_harga_emas --sumber logammulia   # ganti sumber (anekalogam, pegadaian, galeri24, ...)
  manage.py sync_harga_emas --hapus-dummy         # hapus data seed demo sebelum sinkron

Environment (opsional):
  LOGAM_API_BASE  - default https://logam-mulia-api.iamutaki.workers.dev
  LOGAM_API_SOURCE - default anekalogam
"""
import json
import os
import urllib.request
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from worship.models import HargaEmasHarian

DEFAULT_BASE = "https://logam-mulia-api.iamutaki.workers.dev"
DEFAULT_SOURCE = "anekalogam"
SOURCE_LABEL = {
    "anekalogam": "Aneka Logam",
    "logammulia": "Logam Mulia",
    "pegadaian": "Pegadaian",
    "galeri24": "Galeri 24",
    "bankbsi": "Bank BSI",
    "emasku": "Emasku",
}


def _fetch_json(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "almasajid/1.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise CommandError(f"Gagal mengambil data dari {url}: {exc}")


def _pilih_harga(rows):
    """Pilih harga emas per gram (Rp) dari daftar baris API.

    Aturan:
      - hanya material 'gold' dengan sellPrice > 0;
      - utamakan baris berukuran 1 gram (unit 'gr'); bila tidak ada, pakai sellPrice/weight;
      - utamakan materialType standar Antam/Logam Mulia (bukan Certicard / Gift Series);
      - bila masih ada beberapa kandidat, ambil harga tertinggi (konservatif untuk nisab).
    Kembalikan dict tanggal (str ISO) -> (harga_per_gram, materialType).
    """
    per_tanggal = {}
    for r in rows:
        if (r.get("material") or "").lower() != "gold":
            continue
        tgl = r.get("recordedDate")
        weight = float(r.get("weight") or 0)
        sell = float(r.get("sellPrice") or 0)
        unit = (r.get("weightUnit") or "gr").lower()
        if not tgl or sell <= 0 or weight <= 0:
            continue
        if unit not in ("gr", "gram", "g"):
            continue
        tipe = r.get("materialType") or ""
        per_gram = int(round(sell / weight))
        per_tanggal.setdefault(tgl, []).append({
            "tipe": tipe, "per_gram": per_gram, "weight": weight,
            "standar": ("antam" in tipe.lower() or "logam mulia" in tipe.lower())
                        and "certicard" not in tipe.lower() and "gift" not in tipe.lower(),
        })

    hasil = {}
    for tgl, kandidat in per_tanggal.items():
        ber1gram = [k for k in kandidat if abs(k["weight"] - 1) < 1e-6]
        pool = ber1gram or kandidat
        standar = [k for k in pool if k["standar"]]
        pool = standar or pool
        # harga tertinggi dari kandidat terpilih (konservatif untuk nisab)
        best = max(pool, key=lambda k: k["per_gram"])
        hasil[tgl] = (best["per_gram"], best["tipe"])
    return hasil


class Command(BaseCommand):
    help = "Sinkronisasi harga emas harian (Rp/gram, emas 24k) dari Logam Mulia API open-source."

    def add_arguments(self, parser):
        parser.add_argument("--sumber", default=os.environ.get("LOGAM_API_SOURCE", DEFAULT_SOURCE),
                            help="Sumber API: anekalogam (default), logammulia, pegadaian, galeri24, ...")
        parser.add_argument("--base", default=os.environ.get("LOGAM_API_BASE", DEFAULT_BASE),
                            help="Base URL API (default Cloudflare Worker Logam Mulia API)")
        parser.add_argument("--history", action="store_true", help="Impor seluruh riwayat harian, bukan hanya harga terkini")
        parser.add_argument("--length", type=int, default=1000, help="Jumlah baris history per halaman (maks 1000)")
        parser.add_argument("--hapus-dummy", action="store_true", help="Hapus data lama ber-sumber 'seed demo' sebelum sinkron")
        parser.add_argument("--dry-run", action="store_true", help="Tampilkan hasil tanpa menyimpan")

    def handle(self, *args, **options):
        sumber = (options.get("sumber") or DEFAULT_SOURCE).strip().lower()
        base = (options.get("base") or DEFAULT_BASE).rstrip("/")
        if options.get("hapus_dummy") and not options.get("dry_run"):
            dihapus = HargaEmasHarian.objects.filter(sumber="seed demo").delete()[0]
            self.stdout.write(f"Data dummy dihapus: {dihapus} baris.")
        label = SOURCE_LABEL.get(sumber, sumber)
        sumber_txt = f"Logam Mulia API ({label})"

        rows = []
        if options.get("history"):
            page = 1
            while True:
                data = _fetch_json(f"{base}/api/prices/{sumber}/history?length={options['length']}&page={page}")
                if not isinstance(data, dict) or not data.get("success"):
                    raise CommandError(f"Respons API tidak sukses: {str(data)[:200]}")
                batch = data.get("data") or []
                rows.extend(batch)
                pg = data.get("pagination") or {}
                total_pages = int(pg.get("totalPages") or 1)
                if page >= total_pages or not batch:
                    break
                page += 1
        # ambil harga terkini juga (endpoint bisa memakai cache harian)
        latest = _fetch_json(f"{base}/api/prices/{sumber}")
        if isinstance(latest, dict) and latest.get("success") and latest.get("data"):
            rows.extend(latest["data"])
        if not rows:
            raise CommandError("API tidak mengembalikan data harga emas.")

        hasil = _pilih_harga(rows)
        if not hasil:
            raise CommandError("Tidak ada data emas per gram yang valid dari respons API.")

        dibuat = diperbarui = 0
        for tgl_s, (harga, tipe) in sorted(hasil.items()):
            try:
                tgl = date.fromisoformat(tgl_s)
            except ValueError:
                continue
            if options.get("dry_run"):
                harga_txt = f"{harga:,}".replace(",", ".")
                self.stdout.write(f"[dry-run] {tgl.strftime('%d/%m/%Y')}: Rp {harga_txt}/gram ({tipe})")
                continue
            _, created = HargaEmasHarian.objects.update_or_create(
                tanggal=tgl, defaults={"harga_per_gram": harga, "sumber": sumber_txt},
            )
            dibuat += 1 if created else 0
            diperbarui += 0 if created else 1
        if options.get("dry_run"):
            self.stdout.write(f"[dry-run] {len(hasil)} tanggal siap disimpan.")
            return
        terakhir = HargaEmasHarian.objects.order_by("-tanggal").first()
        harga_txt = f"{terakhir.harga_per_gram:,}".replace(",", ".")
        self.stdout.write(self.style.SUCCESS(
            f"Sinkronisasi {sumber_txt} selesai: {dibuat} baru, {diperbarui} diperbarui. "
            f"Data terakhir {terakhir.tanggal.strftime('%d/%m/%Y')}: Rp {harga_txt}/gram."
        ))
