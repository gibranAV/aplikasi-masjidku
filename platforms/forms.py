from django import forms

from .models import PlatformSetting


class PlatformSettingForm(forms.ModelForm):
    class Meta:
        model = PlatformSetting
        fields = ["nama_aplikasi", "kontak_dukungan"]
