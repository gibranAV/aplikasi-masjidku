from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from mosques.models import Masjid

from .models import Role

User = get_user_model()


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "nama@email.com", "class": "login-input"}))
    password = forms.CharField(label="Kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "placeholder": "••••••••", "class": "login-input"}))
    remember = forms.BooleanField(label="Ingat saya", required=False)


class RegisterJamaahForm(forms.Form):
    """Pendaftaran mandiri hanya untuk jamaah/pengunjung (read-only).

    Akun pengurus dan petugas tidak dapat mendaftar sendiri; superadmin yang membuat.
    """

    nama = forms.CharField(label="Nama lengkap", max_length=150)
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    masjid = forms.ModelChoiceField(
        label="Masjid yang diikuti", queryset=Masjid.objects.none(), empty_label="— Pilih masjid —",
    )
    password1 = forms.CharField(label="Kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["masjid"].queryset = Masjid.objects.filter(status="aktif").order_by("nama")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Email sudah terdaftar. Silakan masuk atau reset kata sandi.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kata sandi tidak cocok.")
        if p1:
            validate_password(p1)
        return cleaned


def _role_choices_grouped():
    """Pilihan peran ber-grup (optgroup) untuk form akun superadmin."""
    from .models import Role

    def lbl(codes):
        d = dict(Role.choices)
        return [(c, d.get(c, c)) for c in codes]

    return [
        ("Pimpinan", lbl([Role.KETUA_DKM, Role.WAKIL_KETUA])),
        ("Sekretariat", lbl([Role.SEKRETARIS, Role.ANGGOTA_SEKRETARIS])),
        ("Bidang — Ketua", lbl([
            Role.KETUA_AGAMA, Role.BENDAHARA, Role.KETUA_KADERISASI,
            Role.KETUA_KEAMANAN, Role.KETUA_HUMAS,
        ])),
        ("Bidang — Anggota", lbl([
            Role.ANGGOTA_AGAMA, Role.ANGGOTA_BENDAHARA, Role.ANGGOTA_KADERISASI,
            Role.ANGGOTA_KEAMANAN, Role.ANGGOTA_HUMAS,
        ])),
        ("Wakaf, Petugas & Editor", lbl([Role.BENDAHARA_WAKAF, Role.PETUGAS_IBADAH, Role.EDITOR])),
    ]


def role_choices_grouped():
    """Alias publik untuk dipakai view/template lain."""
    return _role_choices_grouped()


class StaffAccountCreateForm(forms.Form):
    """Pembuatan akun pengurus/petugas oleh superadmin; email + password ditetapkan superadmin."""

    nama = forms.CharField(label="Nama lengkap", max_length=150)
    email = forms.EmailField(label="Email (username login)")
    masjid = forms.ModelChoiceField(label="Masjid", queryset=Masjid.objects.all().order_by("nama"))
    peran = forms.ChoiceField(label="Peran", choices=_role_choices_grouped())
    password1 = forms.CharField(label="Kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    is_active = forms.BooleanField(label="Akun aktif", required=False, initial=True)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("Email sudah digunakan akun lain.")
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kata sandi tidak cocok.")
        if p1:
            validate_password(p1)
        return cleaned


class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autocomplete": "email"}))


class PasswordResetConfirmForm(forms.Form):
    password1 = forms.CharField(label="Kata sandi baru", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi baru", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kata sandi tidak cocok.")
        if p1:
            validate_password(p1)
        return cleaned


class InvitationAcceptForm(forms.Form):
    nama = forms.CharField(label="Nama lengkap", max_length=150)
    password1 = forms.CharField(label="Kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kata sandi tidak cocok.")
        if p1:
            validate_password(p1)
        return cleaned


class AccountForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["nama", "email", "phone"]
        labels = {"nama": "Nama lengkap", "email": "Email", "phone": "Nomor WhatsApp"}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.exclude(pk=self.instance.pk).filter(email=email).exists():
            raise forms.ValidationError("Email sudah digunakan akun lain.")
        return email


class AccountPasswordForm(forms.Form):
    old_password = forms.CharField(label="Kata sandi saat ini", widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
    password1 = forms.CharField(label="Kata sandi baru", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi baru", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        old = self.cleaned_data.get("old_password")
        if not self.user.check_password(old):
            raise forms.ValidationError("Kata sandi saat ini salah.")
        return old

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kata sandi tidak cocok.")
        if p1:
            validate_password(p1, self.user)
        return cleaned
