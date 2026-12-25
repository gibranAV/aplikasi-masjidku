import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.models import Role


class Masjid(models.Model):
    STATUS_CHOICES = [("aktif", "Aktif"), ("suspend", "Suspend")]

    nama = models.CharField("Nama Masjid", max_length=200)
    slug = models.SlugField("Slug (URL)", max_length=200, unique=True, help_text="Gunakan huruf kecil, tanpa spasi")
    alamat = models.CharField("Alamat", max_length=300, blank=True)
    kecamatan = models.CharField("Kecamatan", max_length=100, blank=True)
    kota = models.CharField("Kota/Kabupaten", max_length=100, blank=True)
    provinsi = models.CharField("Provinsi", max_length=100, blank=True)
    lat = models.DecimalField("Latitude", max_digits=10, decimal_places=8, null=True, blank=True)
    lng = models.DecimalField("Longitude", max_digits=11, decimal_places=8, null=True, blank=True)
    zona_waktu = models.CharField("Zona Waktu", max_length=50, default="Asia/Jakarta")
    deskripsi = models.TextField("Deskripsi", blank=True)
    kapasitas = models.PositiveIntegerField("Kapasitas Maksimal", default=500, blank=True)
    fasilitas = models.JSONField("Fasilitas", default=list, blank=True)
    telepon = models.CharField("Telepon", max_length=30, blank=True)
    whatsapp = models.CharField("Nomor WhatsApp", max_length=30, blank=True)
    email = models.EmailField("Email Masjid", max_length=254, blank=True)
    bank_nama = models.CharField("Nama Bank", max_length=100, blank=True)
    bank_cabang = models.CharField("Cabang Bank", max_length=100, blank=True)
    bank_rekening = models.CharField("Nomor Rekening", max_length=100, blank=True)
    rekening_atas_nama = models.CharField("Atas Nama", max_length=150, blank=True)
    logo = models.ImageField("Logo", upload_to="masjid/logo/", null=True, blank=True)
    qris_image = models.ImageField("QRIS Statis", upload_to="masjid/qris/", null=True, blank=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="aktif")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Masjid"
        verbose_name_plural = "Masjid"
        ordering = ["nama"]

    def __str__(self):
        return f"{self.nama} ({self.kota})" if self.kota else self.nama

    def get_absolute_url(self):
        return f"/m/{self.slug}"

    @property
    def is_aktif(self):
        return self.status == "aktif"


class Invitation(models.Model):
    STATUS_CHOICES = [("pending", "Menunggu"), ("accepted", "Diterima"), ("revoked", "Dibatalkan"), ("expired", "Kedaluwarsa")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="undangan")
    email = models.EmailField("Email")
    nama = models.CharField("Nama", max_length=150, blank=True)
    peran = models.CharField("Peran", max_length=20, choices=Role.choices)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    expires_at = models.DateTimeField("Kedaluwarsa")
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="pending")
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="undangan_dibuat")
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Undangan"
        verbose_name_plural = "Undangan"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Undangan {self.email} -> {self.masjid.nama} ({self.get_peran_display()})"

    @property
    def is_valid(self):
        return self.status == "pending" and self.expires_at > timezone.now()


class MasjidGallery(models.Model):
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="galeri")
    foto = models.ImageField("Foto", upload_to="masjid/galeri/")
    keterangan = models.CharField("Keterangan", max_length=200, blank=True)
    urutan = models.PositiveIntegerField("Urutan", default=0)

    class Meta:
        verbose_name = "Galeri Foto"
        verbose_name_plural = "Galeri Foto"
        ordering = ["urutan", "id"]

    def __str__(self):
        return f"{self.masjid.nama} - {self.keterangan or 'Foto'}"


class Membership(models.Model):
    STATUS_AKTIF = "aktif"
    STATUS_TIDAK_AKTIF = "tidak_aktif"
    STATUS_CHOICES = [(STATUS_AKTIF, "Aktif"), (STATUS_TIDAK_AKTIF, "Tidak Aktif")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="anggota")
    peran = models.CharField("Peran", max_length=20, choices=Role.choices)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default=STATUS_AKTIF)
    undangan_diterima = models.BooleanField("Undangan diterima", default=False)
    tanggal_bergabung = models.DateTimeField("Bergabung", auto_now_add=True)
    tanggal_diubah = models.DateTimeField("Diubah", auto_now=True)

    class Meta:
        verbose_name = "Pengurus"
        verbose_name_plural = "Pengurus"
        unique_together = [["user", "masjid"]]
        ordering = ["peran", "user__nama"]

    def __str__(self):
        return f"{self.user.nama} di {self.masjid.nama} ({self.get_peran_display()})"


class MasjidUnit(models.Model):
    nama = models.CharField("Nama Unit", max_length=100)
    deskripsi = models.TextField("Deskripsi", blank=True)
    jenis = models.CharField("Jenis", max_length=50, default="badan_wakaf")
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="units")
    is_active = models.BooleanField("Aktif", default=True)
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)

    class Meta:
        verbose_name = "Unit Masjid"
        verbose_name_plural = "Unit Masjid"
        ordering = ["nama"]
        unique_together = [["masjid", "nama"]]

    def __str__(self):
        return f"{self.nama} - {self.masjid.nama}"


class Announcement(models.Model):
    STATUS_CHOICES = [("draft", "Draft"), ("terbit", "Terbit")]
    TARGET_CHOICES = [("internal", "Internal"), ("public", "Publik")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="pengumuman")
    judul = models.CharField("Judul", max_length=200)
    isi = models.TextField("Isi")
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="draft")
    target = models.CharField("Target", max_length=20, choices=TARGET_CHOICES, default="internal")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="pengumuman_dibuat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    published_at = models.DateTimeField("Dipublikasikan", null=True, blank=True)

    class Meta:
        verbose_name = "Pengumuman"
        verbose_name_plural = "Pengumuman"
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return f"{self.judul} ({self.masjid.nama})"


class DocumentArchive(models.Model):
    JENIS_CHOICES = [
        ("pengumuman", "Pengumuman"),
        ("surat_menyurat", "Surat Menyurat"),
        ("berita", "Berita"),
        ("arsip", "Arsip Umum"),
    ]
    STATUS_CHOICES = [("aktif", "Aktif"), ("arsip", "Arsip")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="arsip_dokumen")
    judul = models.CharField("Judul", max_length=200)
    deskripsi = models.TextField("Deskripsi", blank=True)
    file = models.FileField("File", upload_to="arsip/dokumen/")
    kategori = models.CharField("Kategori", max_length=30, choices=JENIS_CHOICES, default="arsip")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="dokumen_diunggah")
    tanggal_upload = models.DateTimeField("Tanggal Upload", auto_now_add=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="aktif")

    class Meta:
        verbose_name = "Arsip Dokumen"
        verbose_name_plural = "Arsip Dokumen"
        ordering = ["-tanggal_upload"]

    def __str__(self):
        return f"{self.judul} ({self.masjid.nama})"
