from django import forms

from .models import DoaItem, QurbanParticipant, WakafCertificate


class WakafCertificateForm(forms.ModelForm):
    class Meta:
        model = WakafCertificate
        fields = ["nomor", "nama_wakif", "alamat_wakif", "keterangan", "nominal", "tanggal", "kode_verifikasi", "status"]
        widgets = {"tanggal": forms.DateInput(attrs={"type": "date"})}


class QurbanParticipantForm(forms.ModelForm):
    class Meta:
        model = QurbanParticipant
        fields = ["nama", "telefon", "email", "jenis_qurban", "jumlah", "nominal", "keterangan"]
        labels = {"telefon": "Telepon/WhatsApp"}


class DoaItemForm(forms.ModelForm):
    class Meta:
        model = DoaItem
        fields = ["judul", "kategori", "arab", "latin", "arti", "sumber", "urutan", "is_active"]
        widgets = {
            "arab": forms.Textarea(attrs={"rows": 3, "dir": "rtl"}),
            "latin": forms.Textarea(attrs={"rows": 2}),
            "arti": forms.Textarea(attrs={"rows": 2}),
        }
