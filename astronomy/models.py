from django.db import models

from mosques.models import Masjid


class ObservationSite(models.Model):
    """Titik observasi hilal pesisir Indonesia (data referensi global)."""

    nama = models.CharField("Nama Titik", max_length=120)
    provinsi = models.CharField("Provinsi", max_length=100, blank=True)
    lat = models.DecimalField("Latitude", max_digits=10, decimal_places=6)
    lon = models.DecimalField("Longitude", max_digits=11, decimal_places=6)
    elevasi_m = models.PositiveIntegerField("Elevasi (m dpl)", default=0)
    urutan = models.PositiveIntegerField("Urutan", default=0)

    class Meta:
        verbose_name = "Titik Observasi Hilal"
        verbose_name_plural = "Titik Observasi Hilal"
        ordering = ["urutan", "nama"]

    def __str__(self):
        return f"{self.nama} ({self.provinsi})" if self.provinsi else self.nama

    @property
    def koordinat(self):
        return f"{self.lat}, {self.lon}"


class AstronomySetting(models.Model):
    """Parameter hisab & jadwal sholat per masjid."""

    masjid = models.OneToOneField(
        Masjid, on_delete=models.CASCADE, related_name="astronomy_setting"
    )

    # --- Hisab Hilal ---
    titik_observasi = models.ForeignKey(
        ObservationSite, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+", verbose_name="Titik Observasi Default",
    )
    suhu_c = models.DecimalField("Suhu (°C)", max_digits=5, decimal_places=1, default=27)
    tekanan_mbar = models.DecimalField("Tekanan (mbar)", max_digits=6, decimal_places=1, default=1010)
    isbat_adjustment = models.SmallIntegerField("Koreksi Isbat (hari)", default=0)

    # --- Jadwal Sholat ---
    subuh_angle = models.DecimalField("Sudut Subuh", max_digits=5, decimal_places=2, default=-20)
    isya_angle = models.DecimalField("Sudut Isya", max_digits=5, decimal_places=2, default=-18)
    ihtiyati_menit = models.PositiveSmallIntegerField("Ihtiyati (menit)", default=2)

    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Pengaturan Astronomi"
        verbose_name_plural = "Pengaturan Astronomi"

    def __str__(self):
        return f"Astronomi · {self.masjid.nama}"

    @classmethod
    def get_for(cls, masjid):
        obj, _ = cls.objects.get_or_create(masjid=masjid)
        return obj
