import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email wajib diisi")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_platform_admin", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("email_verified", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("Email", unique=True)
    nama = models.CharField("Nama", max_length=150)
    is_platform_admin = models.BooleanField("Superadmin platform", default=False)
    is_active = models.BooleanField("Aktif", default=True)
    is_staff = models.BooleanField("Staf", default=False)
    email_verified = models.BooleanField("Email terverifikasi", default=False)
    phone = models.CharField("Nomor WhatsApp", max_length=30, blank=True)
    date_joined = models.DateTimeField("Terdaftar", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nama"]

    class Meta:
        verbose_name = "Pengguna"
        verbose_name_plural = "Pengguna"
        ordering = ["nama"]

    def __str__(self):
        return f"{self.nama} <{self.email}>"

    def get_full_name(self):
        return self.nama or self.email

    def get_short_name(self):
        return self.nama.split(" ")[0] if self.nama else self.email


class PasswordResetToken(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reset_tokens")
    token = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = secrets.token_urlsafe(40)
        if not self.expires_at:
            self.expires_at = timezone.now() + timedelta(hours=2)
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        return self.expires_at > timezone.now()


class EmailVerificationToken(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verify_tokens")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_valid(self):
        return self.used_at is None

    def mark_used(self):
        self.used_at = timezone.now()
        self.save(update_fields=["used_at"])


class LoginAttempt(models.Model):
    email = models.CharField(max_length=254, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    success = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["email", "created_at"])]


class Role(models.TextChoices):
    # --- Pimpinan ---
    KETUA_DKM = "ketua_dkm", "Ketua DKM"
    WAKIL_KETUA = "wakil_ketua", "Wakil Ketua"
    # --- Sekretariat ---
    SEKRETARIS = "sekretaris", "Sekretaris"
    ANGGOTA_SEKRETARIS = "anggota_sekretaris", "Anggota Sekretaris"
    # --- Bidang: Agama ---
    KETUA_AGAMA = "ketua_agama", "Ketua Bidang Agama"
    ANGGOTA_AGAMA = "anggota_agama", "Anggota Bidang Agama"
    # --- Bidang: Bendahara ---
    BENDAHARA = "bendahara", "Ketua Bidang Bendahara"
    ANGGOTA_BENDAHARA = "anggota_bendahara", "Anggota Bidang Bendahara"
    # --- Bidang: Kaderisasi ---
    KETUA_KADERISASI = "ketua_kaderisasi", "Ketua Bidang Kaderisasi"
    ANGGOTA_KADERISASI = "anggota_kaderisasi", "Anggota Bidang Kaderisasi"
    # --- Bidang: Keamanan ---
    KETUA_KEAMANAN = "ketua_keamanan", "Ketua Bidang Keamanan"
    ANGGOTA_KEAMANAN = "anggota_keamanan", "Anggota Bidang Keamanan"
    # --- Bidang: Humas ---
    KETUA_HUMAS = "ketua_humas", "Ketua Bidang Humas"
    ANGGOTA_HUMAS = "anggota_humas", "Anggota Bidang Humas"
    # --- Wakaf & Petugas ---
    BENDAHARA_WAKAF = "bendahara_wakaf", "Bendahara Wakaf"
    PETUGAS_IBADAH = "petugas_ibadah", "Petugas Ibadah"
    EDITOR = "editor", "Editor (Khutbah/Kajian)"
    # --- Jamaah ---
    JAMAAH = "jamaah", "Jamaah"

    # --- Nilai lama (dipertahankan untuk kompatibilitas data & kode) ---
    ADMIN_DKM = "admin_dkm", "Admin DKM (lama)"
    PENGURUS_IBADAH = "pengurus_ibadah", "Pengurus Ibadah (lama)"


# Pengelompokan peran (dipakai internal)
ROLE_PIMPINAN = ("ketua_dkm", "wakil_ketua", "admin_dkm")
ROLE_SEKRETARIAT = ("sekretaris", "anggota_sekretaris")
ROLE_AGAMA = ("ketua_agama", "anggota_agama", "pengurus_ibadah")
ROLE_BENDAHARA = ("bendahara", "anggota_bendahara")
ROLE_WAKAF = ("bendahara_wakaf",)
ROLE_PETUGAS = ("petugas_ibadah",)
ROLE_EDITOR = ("editor",)


class RolePermission(models.Model):
    """Override matriks izin per peran (diatur superadmin lewat UI).

    Bila ada baris untuk (peran, permission), nilainya menimpa MATRIX default.
    Level: full / read / own / none (none = cabut akses).
    """

    LEVEL_CHOICES = [
        ("full", "Penuh"),
        ("read", "Baca"),
        ("own", "Milik sendiri"),
        ("none", "Tidak ada"),
    ]

    peran = models.CharField("Peran", max_length=40)
    permission = models.CharField("Izin", max_length=80)
    level = models.CharField("Level", max_length=10, choices=LEVEL_CHOICES, default="none")
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Izin Peran (Override)"
        verbose_name_plural = "Izin Peran (Override)"
        unique_together = [["peran", "permission"]]
        ordering = ["peran", "permission"]

    def __str__(self):
        return f"{self.peran} · {self.permission} = {self.level}"
