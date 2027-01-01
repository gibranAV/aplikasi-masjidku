from django.conf import settings
from django.db import models


class PlatformSetting(models.Model):
    nama_aplikasi = models.CharField("Nama Aplikasi", max_length=100, default="Almasajid")
    kontak_dukungan = models.CharField("Kontak Dukungan", max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Pengaturan Platform"
        verbose_name_plural = "Pengaturan Platform"

    def __str__(self):
        return self.nama_aplikasi

    @classmethod
    def current(cls):
        obj = cls.objects.first()
        if not obj:
            obj = cls.objects.create(nama_aplikasi=settings.SITE_NAME)
        return obj
