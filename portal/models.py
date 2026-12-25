from django.conf import settings
from django.db import models

from mosques.models import Masjid


class WakafCertificate(models.Model):
    """Sertifikat wakaf digital (Fase 2)."""
    STATUS_CHOICES = [("aktif", "Aktif"), ("dicabut", "Dicabut")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="sertifikat_wakaf")
    nomor = models.CharField("Nomor Sertifikat", max_length=50, unique=True)
    nama_wakif = models.CharField("Nama Wakif", max_length=150)
    alamat_wakif = models.CharField("Alamat Wakif", max_length=300, blank=True)
    keterangan = models.TextField("Keterangan", blank=True)
    nominal = models.DecimalField("Nominal", max_digits=14, decimal_places=2, null=True, blank=True)
    tanggal = models.DateField("Tanggal")
    kode_verifikasi = models.CharField("Kode Verifikasi", max_length=40, unique=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="aktif")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Sertifikat Wakaf"
        verbose_name_plural = "Sertifikat Wakaf"
        ordering = ["-tanggal"]

    def __str__(self):
        return f"{self.nomor} - {self.nama_wakif}"


class QurbanParticipant(models.Model):
    """Pendaftaran qurban publik (Fase 2)."""
    STATUS_CHOICES = [("terdaftar", "Terdaftar"), ("dikonfirmasi", "Dikonfirmasi"), ("batal", "Batal")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="peserta_qurban")
    nama = models.CharField("Nama Peserta", max_length=150)
    telefon = models.CharField("Telepon", max_length=30, blank=True)
    email = models.EmailField("Email", blank=True)
    jenis_qurban = models.CharField("Jenis Qurban", max_length=30, default="sapi")
    jumlah = models.PositiveIntegerField("Jumlah Hewan", default=1)
    nominal = models.DecimalField("Nominal Setoran", max_digits=14, decimal_places=2, null=True, blank=True)
    keterangan = models.TextField("Keterangan", blank=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="terdaftar")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)

    class Meta:
        verbose_name = "Peserta Qurban"
        verbose_name_plural = "Peserta Qurban"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.nama} ({self.jenis_qurban})"


class DoaItem(models.Model):
    """Kumpulan doa/dzikir statis + tambahan per masjid (Fase 2)."""
    KATEGORI_CHOICES = [("doa", "Doa"), ("dzikir", "Dzikir"), ("wirid", "Wirid")]
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, null=True, blank=True, related_name="doa_items")
    judul = models.CharField("Judul", max_length=150)
    kategori = models.CharField("Kategori", max_length=20, choices=KATEGORI_CHOICES, default="doa")
    arab = models.TextField("Teks Arab", blank=True)
    latin = models.TextField("Transliterasi", blank=True)
    arti = models.TextField("Terjemahan", blank=True)
    sumber = models.CharField("Sumber", max_length=100, blank=True)
    urutan = models.PositiveIntegerField("Urutan", default=0)
    is_active = models.BooleanField("Aktif", default=True)

    class Meta:
        verbose_name = "Doa/Dzikir"
        verbose_name_plural = "Doa/Dzikir"
        ordering = ["kategori", "urutan", "judul"]

    def __str__(self):
        return self.judul
