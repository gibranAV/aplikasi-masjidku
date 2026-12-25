from django.conf import settings
from django.db import models

from mosques.models import Masjid


class Notification(models.Model):
    TIPE_CHOICES = [
        ("info", "Info"),
        ("berhalangan", "Laporan Berhalangan"),
        ("jadwal", "Perubahan Jadwal"),
        ("transaksi", "Transaksi"),
        ("pengumuman", "Pengumuman"),
        ("sistem", "Sistem"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifikasi")
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, null=True, blank=True, related_name="notifikasi")
    judul = models.CharField("Judul", max_length=200)
    isi = models.TextField("Isi", blank=True)
    tipe = models.CharField("Tipe", max_length=30, choices=TIPE_CHOICES, default="info")
    link = models.CharField("Tautan", max_length=300, blank=True)
    is_read = models.BooleanField("Sudah dibaca", default=False)
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)

    class Meta:
        verbose_name = "Notifikasi"
        verbose_name_plural = "Notifikasi"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "created_at"])]

    def __str__(self):
        return f"{self.judul} -> {self.user.nama}"


class PushSubscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.TextField("Endpoint", unique=True)
    p256dh = models.TextField("Kunci p256dh")
    auth = models.TextField("Kunci auth")
    user_agent = models.CharField("User Agent", max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Langganan Push"
        verbose_name_plural = "Langganan Push"

    def as_dict(self):
        return {"endpoint": self.endpoint, "keys": {"p256dh": self.p256dh, "auth": self.auth}}


class NotificationPreference(models.Model):
    """Preferensi notifikasi per pengguna (waktu sholat & pengingat petugas)."""

    SUARA_CHOICES = [
        ("beep", "Beep lembut"),
        ("bell", "Nada lonceng"),
        ("adzan", "Nada adzan"),
    ]
    MENIT_CHOICES = [(30, "30 menit"), (45, "45 menit"), (60, "60 menit"), (90, "90 menit")]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notif_pref"
    )
    # Notif waktu sholat (semua pengguna)
    notif_sholat = models.BooleanField("Notif waktu sholat", default=True)
    suara_sholat = models.BooleanField("Suara notif sholat", default=True)
    # Pengingat petugas (khusus imam bertugas)
    notif_petugas = models.BooleanField("Pengingat tugas imam", default=True)
    suara_petugas = models.BooleanField("Suara pengingat petugas", default=True)
    menit_pengingat = models.PositiveSmallIntegerField("Menit sebelum adzan", default=60)
    # Notif "tandai hadir" untuk imam
    notif_hadir = models.BooleanField("Pengingat tandai hadir", default=True)
    jenis_suara = models.CharField("Jenis suara", max_length=10, choices=SUARA_CHOICES, default="beep")

    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Preferensi Notifikasi"
        verbose_name_plural = "Preferensi Notifikasi"

    def __str__(self):
        return f"Notif · {self.user.nama}"

    @classmethod
    def get_for(cls, user):
        obj, _ = cls.objects.get_or_create(user=user)
        return obj
