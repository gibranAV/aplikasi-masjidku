from django import forms
from django.core.validators import FileExtensionValidator

from accounts.models import Role

from .models import Announcement, DocumentArchive, Masjid, MasjidGallery, Membership


FASILITAS_CHOICES = [
    ("sholat", "Ruang Sholat Ber-AC"),
    ("wudhu", "Area Wudhu & Toilet"),
    ("parkir", "Area Parkir"),
    ("perpustakaan", "Perpustakaan"),
    ("aula", "Aula / Serambi"),
    ("audio", "Sound System"),
    ("cctv", "CCTV"),
    ("wifi", "Wi-Fi"),
    ("roda", "Akses Difabel"),
    ("kantor", "Ruang Sekretariat"),
]


def _check_image(file):
    if not file:
        return file
    if file.size > 5 * 1024 * 1024:
        raise forms.ValidationError("Ukuran file maksimal 5 MB.")
    FileExtensionValidator(["jpg", "jpeg", "png", "webp"])(file)
    return file


def _check_document(file):
    if not file:
        return file
    if file.size > 10 * 1024 * 1024:
        raise forms.ValidationError("Ukuran file maksimal 10 MB.")
    FileExtensionValidator(["pdf", "jpg", "jpeg", "png", "webp", "doc", "docx", "xls", "xlsx"])(file)
    return file


_STYLE_BASE = (
    "w-full rounded-xl border border-slate-200 bg-sage-50 px-3 py-2.5 "
    "text-sm font-medium text-deep outline-none transition "
    "focus:border-emerald-400 focus:bg-white focus:ring-2 focus:ring-emerald-100"
)


def _style_widgets(form):
    """Terapkan kelas Tailwind modern ke widget teks/pilih pada form."""
    for field in form.fields.values():
        w = field.widget
        name = w.__class__.__name__
        if name in ("TextInput", "NumberInput", "EmailInput", "Textarea", "URLInput", "DateInput", "TimeInput"):
            existing = w.attrs.get("class", "")
            w.attrs["class"] = (existing + " " + _STYLE_BASE).strip()
        elif name == "Select":
            existing = w.attrs.get("class", "")
            w.attrs["class"] = (existing + " " + _STYLE_BASE + " font-bold").strip()


class MasjidForm(forms.ModelForm):
    fasilitas = forms.MultipleChoiceField(
        label="Fasilitas",
        choices=FASILITAS_CHOICES,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    lat = forms.DecimalField(
        label="Latitude", max_digits=10, decimal_places=8, required=True, localize=False,
        error_messages={"required": "Koordinat wajib diisi agar jadwal sholat dapat dihitung."},
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal", "placeholder": "-6.07140000"}),
    )
    lng = forms.DecimalField(
        label="Longitude", max_digits=11, decimal_places=8, required=True, localize=False,
        error_messages={"required": "Koordinat wajib diisi agar jadwal sholat dapat dihitung."},
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal", "placeholder": "105.91500000"}),
    )

    class Meta:
        model = Masjid
        fields = [
            "nama", "slug", "alamat", "kecamatan", "kota", "provinsi", "lat", "lng",
            "zona_waktu", "deskripsi", "kapasitas", "fasilitas", "telepon", "whatsapp", "email",
            "bank_nama", "bank_cabang", "bank_rekening", "rekening_atas_nama", "logo", "qris_image",
        ]
        widgets = {
            "deskripsi": forms.Textarea(attrs={"rows": 3}),
            "kapasitas": forms.NumberInput(attrs={"min": 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.initial["fasilitas"] = self.instance.fasilitas or []
        _style_widgets(self)

    def clean_slug(self):
        slug = self.cleaned_data["slug"].lower().strip()
        if Masjid.objects.exclude(pk=self.instance.pk).filter(slug=slug).exists():
            raise forms.ValidationError("Slug sudah digunakan oleh masjid lain.")
        return slug

    def clean_logo(self):
        return _check_image(self.cleaned_data.get("logo"))

    def clean_qris_image(self):
        return _check_image(self.cleaned_data.get("qris_image"))

    def clean_lat(self):
        lat = self.cleaned_data.get("lat")
        if lat is not None and not (-90 <= lat <= 90):
            raise forms.ValidationError("Latitude harus berada antara -90 dan 90.")
        return lat

    def clean_lng(self):
        lng = self.cleaned_data.get("lng")
        if lng is not None and not (-180 <= lng <= 180):
            raise forms.ValidationError("Longitude harus berada antara -180 dan 180.")
        return lng

    def clean(self):
        cleaned = super().clean()
        cleaned["fasilitas"] = list(cleaned.get("fasilitas") or [])
        return cleaned


class GalleryForm(forms.ModelForm):
    class Meta:
        model = MasjidGallery
        fields = ["foto", "keterangan", "urutan"]

    def clean_foto(self):
        return _check_image(self.cleaned_data.get("foto"))


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ["judul", "isi", "status", "target"]
        widgets = {"isi": forms.Textarea(attrs={"rows": 4})}


class DocumentArchiveForm(forms.ModelForm):
    class Meta:
        model = DocumentArchive
        fields = ["judul", "deskripsi", "file", "kategori"]
        widgets = {"deskripsi": forms.Textarea(attrs={"rows": 3})}

    def clean_file(self):
        return _check_document(self.cleaned_data.get("file"))


ZONA_CHOICES = [
    ("Asia/Jakarta", "WIB · Asia/Jakarta"),
    ("Asia/Makassar", "WITA · Asia/Makassar"),
    ("Asia/Jayapura", "WIT · Asia/Jayapura"),
]


class MasjidSettingsForm(forms.ModelForm):
    zona_waktu = forms.ChoiceField(label="Zona waktu", choices=ZONA_CHOICES)
    lat = forms.DecimalField(
        label="Latitude", max_digits=10, decimal_places=8, required=True, localize=False,
        error_messages={"required": "Koordinat wajib diisi agar jadwal sholat dapat dihitung."},
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal", "placeholder": "-6.07140000"}),
    )
    lng = forms.DecimalField(
        label="Longitude", max_digits=11, decimal_places=8, required=True, localize=False,
        error_messages={"required": "Koordinat wajib diisi agar jadwal sholat dapat dihitung."},
        widget=forms.NumberInput(attrs={"step": "any", "inputmode": "decimal", "placeholder": "105.91500000"}),
    )

    class Meta:
        model = Masjid
        fields = ["lat", "lng", "zona_waktu", "telepon", "whatsapp", "email"]
        widgets = {
            "telepon": forms.TextInput(attrs={"placeholder": "0254-xxxxxx"}),
            "whatsapp": forms.TextInput(attrs={"placeholder": "0812xxxxxxx"}),
        }

    def clean_lat(self):
        lat = self.cleaned_data.get("lat")
        if lat is not None and not (-90 <= lat <= 90):
            raise forms.ValidationError("Latitude harus berada antara -90 dan 90.")
        return lat

    def clean_lng(self):
        lng = self.cleaned_data.get("lng")
        if lng is not None and not (-180 <= lng <= 180):
            raise forms.ValidationError("Longitude harus berada antara -180 dan 180.")
        return lng
