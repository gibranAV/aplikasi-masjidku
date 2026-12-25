from decimal import Decimal

from django.conf import settings
from django.db import models

from mosques.models import Masjid, MasjidUnit


SCOPE_CHOICES = [("masjid", "Keuangan Masjid"), ("wakaf", "Keuangan Wakaf")]


class FundCategory(models.Model):
    JENIS_CHOICES = [("donasi", "Donasi"), ("operasional", "Operasional"), ("lainnya", "Lain-lain")]
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="kategori_dana")
    scope = models.CharField("Lingkungan", max_length=10, choices=SCOPE_CHOICES, default="masjid", db_index=True)
    nama = models.CharField("Nama Kategori", max_length=100)
    jenis = models.CharField("Jenis Dana", max_length=20, choices=JENIS_CHOICES, default="donasi")
    is_active = models.BooleanField("Aktif", default=True)

    class Meta:
        verbose_name = "Kategori Dana"
        verbose_name_plural = "Kategori Dana"
        unique_together = [["masjid", "scope", "nama"]]
        ordering = ["nama"]

    def __str__(self):
        return f"{self.nama} ({self.get_jenis_display()})"


class TransactionQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_void=False)


class Transaction(models.Model):
    JENIS_CHOICES = [("masuk", "Masuk"), ("keluar", "Keluar")]
    METODE_CHOICES = [("tunai", "Tunai"), ("transfer", "Transfer"), ("qris", "QRIS Manual")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="transaksi")
    scope = models.CharField("Lingkungan", max_length=10, choices=SCOPE_CHOICES, default="masjid", db_index=True)
    unit = models.ForeignKey(MasjidUnit, on_delete=models.PROTECT, null=True, blank=True, related_name="transaksi")
    jenis = models.CharField("Jenis", max_length=10, choices=JENIS_CHOICES)
    kategori = models.ForeignKey(FundCategory, on_delete=models.PROTECT, related_name="transaksi")
    nominal = models.DecimalField("Nominal", max_digits=14, decimal_places=2)
    tanggal = models.DateField("Tanggal")
    metode = models.CharField("Metode", max_length=20, choices=METODE_CHOICES, default="tunai")
    keterangan = models.TextField("Keterangan", blank=True)
    referensi = models.CharField("Nomor Referensi", max_length=100, blank=True)
    bukti = models.FileField("Lampiran Bukti", upload_to="transaksi/bukti/", null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="transaksi_dibuat")
    is_void = models.BooleanField("Void", default=False)
    void_reason = models.TextField("Alasan Void", blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="transaksi_void")
    voided_at = models.DateTimeField("Waktu Void", null=True, blank=True)
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    objects = TransactionQuerySet.as_manager()

    class Meta:
        verbose_name = "Transaksi"
        verbose_name_plural = "Transaksi"
        ordering = ["-tanggal", "-id"]
        indexes = [
            models.Index(fields=["masjid", "tanggal"]),
            models.Index(fields=["masjid", "jenis"]),
            models.Index(fields=["masjid", "unit", "tanggal"]),
            models.Index(fields=["masjid", "scope", "tanggal"]),
        ]

    def __str__(self):
        return f"{self.get_jenis_display()} Rp{self.nominal} - {self.kategori}"

    @property
    def signed_amount(self):
        return self.nominal if self.jenis == "masuk" else -self.nominal


class Budget(models.Model):
    JENIS_CHOICES = [("masuk", "Target Pemasukan"), ("keluar", "Batas Pengeluaran")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="anggaran")
    scope = models.CharField("Lingkungan", max_length=10, choices=SCOPE_CHOICES, default="masjid", db_index=True)
    kategori = models.ForeignKey(FundCategory, on_delete=models.CASCADE, related_name="anggaran")
    periode = models.DateField("Periode", help_text="Tanggal 1 pada bulan anggaran")
    jenis = models.CharField("Jenis", max_length=10, choices=JENIS_CHOICES, default="keluar")
    nominal = models.DecimalField("Nominal", max_digits=14, decimal_places=2)
    catatan = models.CharField("Catatan", max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="anggaran_dibuat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Anggaran"
        verbose_name_plural = "Anggaran"
        unique_together = [["masjid", "kategori", "periode", "jenis"]]
        ordering = ["-periode", "kategori__nama"]

    def __str__(self):
        return f"{self.kategori.nama} {self.periode:%m/%Y} ({self.get_jenis_display()})"


class AuditLog(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs")
    masjid = models.ForeignKey(Masjid, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_logs")
    aksi = models.CharField("Aksi", max_length=100)
    objek = models.CharField("Objek", max_length=200, blank=True)
    objek_id = models.CharField("ID Objek", max_length=50, blank=True)
    ringkasan = models.TextField("Ringkasan", blank=True)
    data_sebelum = models.JSONField("Sebelum", default=dict, blank=True)
    data_sesudah = models.JSONField("Sesudah", default=dict, blank=True)
    ip = models.GenericIPAddressField("IP", null=True, blank=True)
    waktu = models.DateTimeField("Waktu", auto_now_add=True)

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Log"
        ordering = ["-waktu"]
        indexes = [models.Index(fields=["masjid", "waktu"]), models.Index(fields=["user", "waktu"])]

    def __str__(self):
        return f"{self.aksi} - {self.objek} ({self.waktu:%d/%m/%Y %H:%M})"
