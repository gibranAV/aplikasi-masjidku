from datetime import date

from django import forms

from .khutbah_blocks import normalize_blocks
from .models import AvailabilityReport, FridaySchedule, ImamRuleConfig, KajianEvent, Khutbah, OfficerProfile, RawatibSchedule


class OfficerForm(forms.ModelForm):
    class Meta:
        model = OfficerProfile
        fields = ["nama", "kategori", "peran", "kontak", "foto", "user", "is_active"]
        labels = {"user": "Akun pengguna tertaut (opsional)"}

    def __init__(self, *args, masjid=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.masjid = masjid
        self.fields["nama"].widget.attrs.update({"placeholder": "mis. Ust. Ahmad"})
        self.fields["kontak"].widget.attrs.update({"placeholder": "08xxxxxxxxxx"})
        self.fields["peran"].widget.attrs["id"] = "id_peran"
        self.fields["kategori"].widget.attrs["id"] = "id_kategori"
        # #8: akun pengguna hanya dari anggota aktif masjid ini
        if masjid is not None:
            from accounts.models import User
            from mosques.models import Membership

            user_ids = Membership.objects.filter(masjid=masjid, status="aktif").values_list("user_id", flat=True)
            self.fields["user"].queryset = User.objects.filter(pk__in=user_ids, is_active=True).order_by("nama")
        self.fields["user"].required = False
        self.fields["user"].help_text = "Tautkan agar petugas dapat konfirmasi/badal hanya pada jadwal miliknya."
        self.fields["foto"].help_text = "Format JPG/PNG/WebP, maksimal 5 MB."

    def clean_foto(self):
        # #3: validasi ukuran & ekstensi gambar (standar proyek)
        from django.core.validators import FileExtensionValidator

        file = self.cleaned_data.get("foto")
        if not file:
            return file
        if file.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Ukuran file maksimal 5 MB.")
        FileExtensionValidator(["jpg", "jpeg", "png", "webp"])(file)
        return file

    def clean_nama(self):
        nama = self.cleaned_data["nama"].strip()
        if not nama:
            raise forms.ValidationError("Nama wajib diisi.")
        qs = OfficerProfile.objects.filter(masjid=self.masjid, nama__iexact=nama)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Nama petugas dengan nama ini sudah ada.")
        return nama

    def clean(self):
        cleaned = super().clean()
        kategori = cleaned.get("kategori")
        peran = cleaned.get("peran")
        valid = OfficerProfile.PERAN_PER_KATEGORI.get(kategori, [])
        if peran and valid and peran not in valid:
            self.add_error("peran", "Peran tidak sesuai dengan kelompok petugas.")
        if self.instance.pk and kategori and self.instance.kategori != kategori and officer_pemakaian(self.instance):
            self.add_error("kategori", "Tidak dapat dipindah kelompok karena sudah dipakai di jadwal.")
        return cleaned


def officer_pemakaian(officer):
    """Daftar lokasi jadwal/aturan yang memakai petugas; kosong berarti aman dihapus."""
    from .models import ImamOverrideLog, ImamRuleConfig

    dipakai = []
    if FridaySchedule.objects.filter(imam=officer).exists():
        dipakai.append("Jadwal Jum'at (imam)")
    if FridaySchedule.objects.filter(khotib=officer).exists():
        dipakai.append("Jadwal Jum'at (khotib)")
    if FridaySchedule.objects.filter(muadzin=officer).exists():
        dipakai.append("Jadwal Jum'at (muadzin)")
    if RawatibSchedule.objects.filter(officer=officer).exists():
        dipakai.append("Jadwal rawatib")
    if ImamOverrideLog.objects.filter(imam_utama=officer).exists() or ImamOverrideLog.objects.filter(imam_badal=officer).exists():
        dipakai.append("Riwayat badal")
    if AvailabilityReport.objects.filter(officer=officer).exists():
        dipakai.append("Laporan berhalangan")
    cfg = ImamRuleConfig.objects.filter(masjid=officer.masjid).first()
    if cfg:
        pk = officer.pk
        if pk in (cfg.tetap or {}).values():
            dipakai.append("Aturan · Jadwal tetap")
        if pk in (cfg.malam_jumat or {}).values():
            dipakai.append("Aturan · Malam Jumat")
        for row in (cfg.subuh_pola or []):
            if pk in (row or []):
                dipakai.append("Aturan · Rotasi Subuh")
                break
    if not officer.peran_valid() and not dipakai:
        return []
    # dedupe, jaga urutan
    out = []
    for item in dipakai:
        if item not in out:
            out.append(item)
    return out


class RawatibForm(forms.ModelForm):
    class Meta:
        model = RawatibSchedule
        fields = ["tanggal", "sholat", "sebagai", "officer", "status", "catatan"]
        widgets = {"tanggal": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, masjid=None, **kwargs):
        super().__init__(*args, **kwargs)
        if masjid is not None:
            # #2: rawatib harian hanya petugas harian aktif
            self.fields["officer"].queryset = OfficerProfile.objects.filter(
                masjid=masjid, is_active=True, kategori="harian"
            ).order_by("nama")


class AvailabilityForm(forms.ModelForm):
    class Meta:
        model = AvailabilityReport
        fields = ["officer", "tanggal", "waktu", "alasan"]
        widgets = {"tanggal": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, masjid=None, **kwargs):
        super().__init__(*args, **kwargs)
        if masjid is not None:
            # #2: laporan berhalangan mengikuti kategori waktu sholat (jumat -> petugas jumat)
            kategori = "jumat" if (self.initial.get("waktu") == "jumat" or self.data.get("waktu") == "jumat") else "harian"
            self.fields["officer"].queryset = OfficerProfile.objects.filter(
                masjid=masjid, is_active=True, kategori=kategori
            ).order_by("nama")


class KhutbahForm(forms.ModelForm):
    class Meta:
        model = Khutbah
        fields = ["judul", "penyusun", "tanggal", "kategori", "lampiran", "status"]
        widgets = {
            "tanggal": forms.DateInput(attrs={"type": "date"}),
        }


class KajianForm(forms.ModelForm):
    class Meta:
        model = KajianEvent
        fields = ["judul", "pemateri", "mulai", "selesai", "lokasi", "deskripsi", "pengulangan", "status"]
        widgets = {
            "mulai": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "selesai": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "deskripsi": forms.Textarea(attrs={"rows": 3}),
        }


class KajianEditorForm(forms.ModelForm):
    """Form editor naskah kajian (model blok, seperti Khutbah).

    Tanggal disimpan ke field `mulai` (sebagai tanggal 00:00).
    """

    tanggal = forms.DateField(label="Tanggal", widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = KajianEvent
        fields = ["judul", "pemateri", "lokasi", "kategori", "status"]
        labels = {"pemateri": "Pemateri / Kontributor", "lokasi": "Lokasi (opsional)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.mulai:
            self.fields["tanggal"].initial = self.instance.mulai.date()
        self.fields["lokasi"].required = False

    def clean(self):
        cleaned = super().clean()
        tgl = cleaned.get("tanggal")
        if tgl is not None:
            cleaned["mulai"] = tgl
        return cleaned

    def save(self, commit=True):
        from django.utils import timezone as tz

        obj = super().save(commit=False)
        tgl = self.cleaned_data.get("tanggal")
        if tgl is not None:
            from datetime import datetime, time as dtime

            obj.mulai = tz.make_aware(datetime.combine(tgl, dtime.min))
        if commit:
            obj.save()
        return obj


MAX_IMAM_ROTATION = 6


class ImamRuleForm(forms.Form):
    """Form aturan imam: jadwal tetap, Malam Jumat ganjil/genap, pola Subuh 5 pekan x 7 hari."""

    def __init__(self, *args, masjid=None, config=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.masjid = masjid
        self.config = config
        self.petugas = OfficerProfile.objects.filter(masjid=masjid, is_active=True, kategori="harian").order_by("nama") if masjid else OfficerProfile.objects.none()
        tetap = (config.tetap if config else {}) or {}
        malam = (config.malam_jumat if config else {}) or {}
        pola = (config.subuh_pola if config else None) or [[None] * 7 for _ in range(5)]

        for w in ("Dzuhur", "Ashar", "Maghrib", "Isya"):
            self.fields[f"tetap_{w.lower()}"] = forms.ModelChoiceField(
                queryset=self.petugas, required=False, label=w, initial=tetap.get(w),
                empty_label="— Belum diatur —",
            )
        self.fields["malam_ganjil"] = forms.ModelChoiceField(
            queryset=self.petugas, required=False, label="Pekan Ganjil (I, III, V)",
            initial=malam.get("ganjil"), empty_label="— Belum diatur —",
        )
        self.fields["malam_genap"] = forms.ModelChoiceField(
            queryset=self.petugas, required=False, label="Pekan Genap (II, IV)",
            initial=malam.get("genap"), empty_label="— Belum diatur —",
        )
        for p in range(5):
            for wd in range(7):
                try:
                    init = pola[p][wd]
                except (IndexError, TypeError):
                    init = None
                self.fields[f"subuh_{p}_{wd}"] = forms.ModelChoiceField(
                    queryset=self.petugas, required=False, label="", initial=init,
                    empty_label="—",
                )

    def simpan(self):
        c = self.cleaned_data
        tetap = {}
        for w in ("Dzuhur", "Ashar", "Maghrib", "Isya"):
            o = c.get(f"tetap_{w.lower()}")
            tetap[w] = o.pk if o else None
        malam = {
            "ganjil": c["malam_ganjil"].pk if c.get("malam_ganjil") else None,
            "genap": c["malam_genap"].pk if c.get("malam_genap") else None,
        }
        pola = []
        for p in range(5):
            row = []
            for wd in range(7):
                o = c.get(f"subuh_{p}_{wd}")
                row.append(o.pk if o else None)
            pola.append(row)
        cfg, _ = ImamRuleConfig.objects.update_or_create(
            masjid=self.masjid,
            defaults={"tetap": tetap, "malam_jumat": malam, "subuh_pola": pola},
        )
        return cfg


class FridayScheduleForm(forms.ModelForm):
    tanggal = forms.DateField(label="Tanggal Jumat", widget=forms.DateInput(attrs={"type": "date"}))

    class Meta:
        model = FridaySchedule
        fields = ["tanggal", "imam", "khotib", "muadzin", "catatan"]

    def __init__(self, *args, masjid=None, **kwargs):
        self.masjid = masjid
        super().__init__(*args, **kwargs)
        petugas = OfficerProfile.objects.filter(masjid=masjid, is_active=True, kategori="jumat") if masjid else OfficerProfile.objects.none()
        for field in ("imam", "khotib", "muadzin"):
            self.fields[field].queryset = petugas

    def clean_tanggal(self):
        tanggal = self.cleaned_data["tanggal"]
        if tanggal.weekday() != 4:
            raise forms.ValidationError("Tanggal harus jatuh pada hari Jumat.")
        return tanggal
