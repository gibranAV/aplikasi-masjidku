from django.contrib import admin

from .models import AstronomySetting, ObservationSite


@admin.register(ObservationSite)
class ObservationSiteAdmin(admin.ModelAdmin):
    list_display = ("nama", "provinsi", "lat", "lon", "elevasi_m", "urutan")
    list_filter = ("provinsi",)
    search_fields = ("nama", "provinsi")
    ordering = ("urutan", "nama")


@admin.register(AstronomySetting)
class AstronomySettingAdmin(admin.ModelAdmin):
    list_display = ("masjid", "titik_observasi", "subuh_angle", "isya_angle", "ihtiyati_menit")
    search_fields = ("masjid__nama",)
    autocomplete_fields = ()
