from django.conf import settings
from django.db import models


class DashboardWidget(models.Model):
    """Preferensi widget dashboard per pengguna.

    Menyimpan daftar widget aktif (urutan) yang dipilih pengguna. Widget yang
    tersedia ditentukan oleh peran/izin; yang disimpan di sini hanya pilihan user.
    `widgets` = list id widget, urut sesuai tampilan.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dashboard_widgets"
    )
    widgets = models.JSONField("Widget aktif", default=list, blank=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Widget Dashboard"
        verbose_name_plural = "Widget Dashboard"

    def __str__(self):
        return f"Widget · {self.user.nama}"

    @classmethod
    def get_for(cls, user):
        obj, _ = cls.objects.get_or_create(user=user)
        return obj
