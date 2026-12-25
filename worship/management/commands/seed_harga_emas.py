"""Seed data dummy harga emas 24k/gram untuk demo menu Kalkulator.

Mengisi HargaEmasHarian untuk 180 hari terakhir secara deterministik sehingga
nisab (rata-rata 3 bulan sebelumnya) dapat langsung dihitung.
"""
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from worship.models import HargaEmasHarian


def _harga_hari(tanggal, akhir):
    """Harga dummy deterministik (tren naik + gelombang + noise)."""
    i = (tanggal - (akhir - timedelta(days=179))).days
    base = 1_074_000
    trend = i * 420
    wave = 9500 * (1 if (i // 7) % 2 == 0 else -1) * 0.4
    noise = 3000 * ((i * 37) % 11 - 5) / 5
    return int(round(base + trend + wave + noise))


class Command(BaseCommand):
    help = "Seed data dummy harga emas harian (180 hari) untuk kalkulator zakat."

    def add_arguments(self, parser):
        parser.add_argument("--hari", type=int, default=180, help="Jumlah hari ke belakang (default 180)")

    def handle(self, *args, **options):
        hari = max(1, int(options["hari"]))
        akhir = date.today()
        dibuat = 0
        for i in range(hari):
            tgl = akhir - timedelta(days=hari - 1 - i)
            harga = _harga_hari(tgl, akhir)
            obj, created = HargaEmasHarian.objects.update_or_create(
                tanggal=tgl, defaults={"harga_per_gram": harga, "sumber": "seed demo"},
            )
            dibuat += 1 if created else 0
        self.stdout.write(self.style.SUCCESS(
            f"Seed harga emas selesai: {hari} hari diproses ({dibuat} baru) sampai {akhir:%d/%m/%Y}."
        ))
