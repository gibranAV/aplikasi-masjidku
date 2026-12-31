"""Kirim notifikasi waktu sholat & pengingat petugas imam.

Dijalankan berkala (cron tiap menit, atau Celery beat). Untuk setiap masjid aktif:
- Saat tepat masuk waktu sholat -> notif ke semua anggota aktif (yang mengaktifkan notif sholat).
- Pada menit pengingat (default 60 menit) sebelum adzan -> notif ke imam yang bertugas.

Idempotensi dijaga via cache key per (masjid, tanggal, waktu, jenis) agar
tidak dobel bila cron jalan lebih dari sekali di menit yang sama.
"""
from datetime import datetime, timedelta

from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.utils import timezone

from mosques.models import Masjid
from notifications.models import NotificationPreference
from notifications.services import push_and_store
from worship import imam_rules
from worship.models import PrayerTime

WAKTU_LABEL = {
    "subuh": "Subuh", "dzuhur": "Dzuhur", "ashar": "Ashar",
    "maghrib": "Maghrib", "isya": "Isya",
}


class Command(BaseCommand):
    help = "Kirim notifikasi waktu sholat dan pengingat petugas imam."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Tampilkan tanpa mengirim.")

    def handle(self, *args, **opts):
        dry = opts.get("dry_run", False)
        now = timezone.localtime()
        today = now.date()
        # Bulatkan ke menit (abaikan detik) untuk pencocokan.
        now_min = now.replace(second=0, microsecond=0)

        total_sholat = 0
        total_imam = 0

        masjid_qs = Masjid.objects.filter(status="aktif")
        for masjid in masjid_qs:
            jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=today).first()
            if not jadwal:
                # Pastikan jadwal hari ini tersedia walau tidak ada yang membuka
                # dashboard (dashboard memuat jadwal secara lazy).
                from worship.services import refresh_jadwal_harian

                jadwal = refresh_jadwal_harian(masjid, today)
            if not jadwal:
                continue

            for key, label in WAKTU_LABEL.items():
                jam = getattr(jadwal, key, None)
                if not jam:
                    continue
                adzan_dt = timezone.make_aware(datetime.combine(today, jam))

                # --- 1) Notif masuk waktu sholat (tepat di menit adzan) ---
                if adzan_dt == now_min:
                    ck = f"notif:adzan:{masjid.pk}:{today}:{key}"
                    if not cache.get(ck):
                        total_sholat += self._kirim_adzan(masjid, label, dry)
                        if not dry:
                            cache.set(ck, True, 3600)

                # --- 2) Pengingat imam X menit sebelum adzan ---
                imam = imam_rules.imam_bertugas(masjid, today, label)
                officer = (imam or {}).get("imam") if isinstance(imam, dict) else None
                if officer and getattr(officer, "user_id", None):
                    pref_menit_probe = NotificationPreference.get_for(officer.user)
                    menit = pref_menit_probe.menit_pengingat or 60
                    remind_dt = adzan_dt - timedelta(minutes=menit)
                    if remind_dt == now_min:
                        ck = f"notif:imam:{masjid.pk}:{today}:{key}:{menit}"
                        if not cache.get(ck):
                            total_imam += self._kirim_imam(masjid, officer, label, adzan_dt, dry)
                            if not dry:
                                cache.set(ck, True, 6 * 3600)

        self.stdout.write(self.style.SUCCESS(
            f"Selesai. Notif sholat: {total_sholat}, pengingat imam: {total_imam}"
            + (" (dry-run)" if dry else "")
        ))

    def _anggota_aktif(self, masjid):
        from accounts.models import User
        ids = masjid.anggota.filter(status="aktif").values_list("user_id", flat=True)
        return User.objects.filter(id__in=list(ids), is_active=True)

    def _kirim_adzan(self, masjid, label, dry):
        n = 0
        for user in self._anggota_aktif(masjid):
            pref = NotificationPreference.get_for(user)
            if not pref.notif_sholat:
                continue
            if dry:
                n += 1
                continue
            push_and_store(
                user, masjid=masjid,
                judul=f"Waktu {label} telah masuk",
                isi=f"Telah masuk waktu sholat {label} di {masjid.nama}. Mari tunaikan berjamaah.",
                tipe="jadwal", link="/ibadah/jadwal/",
                suara=pref.suara_sholat,
            )
            n += 1
        return n

    def _kirim_imam(self, masjid, officer, label, adzan_dt, dry):
        pref = NotificationPreference.get_for(officer.user)
        if not pref.notif_petugas:
            return 0
        if dry:
            return 1
        jam = timezone.localtime(adzan_dt).strftime("%H:%M")
        push_and_store(
            officer.user, masjid=masjid,
            judul=f"Pengingat Tugas Imam — {label}",
            isi=f"Anda bertugas sebagai imam {label} pukul {jam} di {masjid.nama}. "
                f"Bersiap dan jangan lupa tandai hadir.",
            tipe="jadwal", link="/ibadah/imam/",
            suara=pref.suara_petugas,
        )
        return 1
