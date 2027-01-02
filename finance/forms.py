from datetime import date

from django import forms

from .models import Budget, FundCategory, Transaction
from mosques.models import MasjidUnit


class FundCategoryForm(forms.ModelForm):
    class Meta:
        model = FundCategory
        fields = ["nama", "jenis", "is_active"]

    def __init__(self, *args, scope="masjid", **kwargs):
        self.scope = scope
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.scope = self.scope
        if commit:
            obj.save()
        return obj


class UnitForm(forms.ModelForm):
    class Meta:
        model = MasjidUnit
        fields = ["nama", "jenis", "deskripsi", "is_active"]
        widgets = {"deskripsi": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, masjid=None, **kwargs):
        self.masjid = masjid
        super().__init__(*args, **kwargs)
        self.fields["deskripsi"].required = False

    def clean_nama(self):
        nama = self.cleaned_data["nama"].strip()
        qs = MasjidUnit.objects.filter(masjid=self.masjid, nama__iexact=nama)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Unit dengan nama ini sudah ada di masjid Anda.")
        return nama


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ["unit", "jenis", "kategori", "nominal", "tanggal", "metode", "keterangan", "referensi", "bukti"]
        widgets = {
            "tanggal": forms.DateInput(attrs={"type": "date"}),
            "keterangan": forms.Textarea(attrs={"rows": 2}),
            "nominal": forms.TextInput(
                attrs={"inputmode": "decimal", "autocomplete": "off", "placeholder": "0"}
            ),
            "bukti": forms.ClearableFileInput(attrs={"accept": "image/*,application/pdf"}),
        }

    def __init__(self, *args, masjid=None, scope="masjid", **kwargs):
        self.masjid = masjid
        self.scope = scope
        super().__init__(*args, **kwargs)
        if masjid is not None:
            self.fields["kategori"].queryset = FundCategory.objects.filter(masjid=masjid, scope=scope)
            self.fields["unit"].queryset = masjid.units.all()
        else:
            self.fields["kategori"].queryset = FundCategory.objects.none()
            self.fields["unit"].queryset = MasjidUnit.objects.none()
        self.fields["bukti"].required = False
        self.fields["referensi"].required = False
        self.fields["keterangan"].required = False
        # Buang opsi kosong "---------" pada jenis; cukup Masuk/Keluar.
        self.fields["jenis"].choices = [(v, t) for v, t in self.fields["jenis"].choices if v]
        if not self.instance.pk and not self.is_bound:
            self.initial.setdefault("tanggal", date.today())

    def clean_bukti(self):
        f = self.cleaned_data.get("bukti")
        if f and not isinstance(f, str):
            if f.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Ukuran bukti maksimal 5 MB.")
            from django.core.validators import FileExtensionValidator
            FileExtensionValidator(["jpg", "jpeg", "png", "webp", "pdf"])(f)
        return f


class BudgetForm(forms.ModelForm):
    periode = forms.DateField(label="Periode", widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = Budget
        fields = ["kategori", "jenis", "periode", "nominal", "catatan"]

    def __init__(self, *args, masjid=None, scope="masjid", **kwargs):
        self.masjid = masjid
        self.scope = scope
        super().__init__(*args, **kwargs)
        self.fields["kategori"].queryset = (
            FundCategory.objects.filter(masjid=masjid, scope=scope) if masjid else FundCategory.objects.none()
        )
        if not self.instance.pk:
            self.initial.setdefault("periode", date.today().replace(day=1))

    def clean_periode(self):
        return self.cleaned_data["periode"].replace(day=1)
