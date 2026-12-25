from datetime import date

from django.conf import settings
from django.db import models
from django.utils import timezone

from mosques.models import Masjid


class PrayerTime(models.Model):
    SHOLAT_TIMES = ["imsak", "subuh", "terbit", "dhuha", "dzuhur", "ashar", "maghrib", "isya"]
    SOURCE_CHOICES = [("falak", "Hisab Falak (Skyfield)"), ("api", "API"), ("manual", "Manual")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="jadwal_sholat")
    tanggal = models.DateField("Tanggal")
    imsak = models.TimeField("Imsak", null=True, blank=True)
    subuh = models.TimeField("Subuh", null=True, blank=True)
    terbit = models.TimeField("Terbit", null=True, blank=True)
    dhuha = models.TimeField("Dhuha", null=True, blank=True)
    dzuhur = models.TimeField("Dzuhur", null=True, blank=True)
    ashar = models.TimeField("Ashar", null=True, blank=True)
    maghrib = models.TimeField("Maghrib", null=True, blank=True)
    isya = models.TimeField("Isya", null=True, blank=True)
    source = models.CharField("Sumber", max_length=20, choices=SOURCE_CHOICES, default="manual")
    fetched_at = models.DateTimeField("Diambil Pada", null=True, blank=True)

    class Meta:
        verbose_name = "Jadwal Sholat"
        verbose_name_plural = "Jadwal Sholat"
        unique_together = ["masjid", "tanggal"]
        ordering = ["-tanggal"]

    def __str__(self):
        return f"Jadwal Sholat {self.masjid.nama} - {self.tanggal}"

    def time_for(self, name):
        return getattr(self, name, None)

    def as_dict(self):
        return {name: getattr(self, name) for name in self.SHOLAT_TIMES}


class OfficerProfile(models.Model):
    KATEGORI_CHOICES = [("harian", "Petugas Harian"), ("jumat", "Petugas Jum'at")]
    PERAN_CHOICES = [("imam", "Imam"), ("muadzin", "Muadzin"), ("khotib", "Khotib"), ("bilal", "Bilal")]
    PERAN_PER_KATEGORI = {"harian": ["imam", "muadzin", "bilal"], "jumat": ["khotib", "imam", "muadzin"]}

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="petugas")
    nama = models.CharField("Nama", max_length=150)
    kategori = models.CharField("Kelompok Petugas", max_length=10, choices=KATEGORI_CHOICES, default="harian")
    peran = models.CharField("Jenis Tugas", max_length=20, choices=PERAN_CHOICES)
    kontak = models.CharField("Kontak", max_length=100, blank=True)
    foto = models.ImageField("Foto", upload_to="petugas/foto/", null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="officer_profiles")
    is_active = models.BooleanField("Status Aktif", default=True)
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Petugas Ibadah"
        verbose_name_plural = "Petugas Ibadah"
        ordering = ["kategori", "nama"]

    def __str__(self):
        return f"{self.nama} ({self.peran_label()})"

    def peran_label(self):
        if self.kategori == "jumat" and self.peran == "imam":
            return "Imam Jum'at"
        return self.get_peran_display()

    def peran_valid(self):
        return self.peran in self.PERAN_PER_KATEGORI.get(self.kategori, [])


class RawatibSchedule(models.Model):
    SHOLAT_CHOICES = [
        ("subuh", "Subuh"),
        ("dzuhur", "Dzuhur"),
        ("ashar", "Ashar"),
        ("maghrib", "Maghrib"),
        ("isya", "Isya"),
        ("jumat", "Jumat"),
    ]
    PERAN_CHOICES = [("imam", "Imam"), ("muadzin", "Muadzin"), ("khotib", "Khotib"), ("bilal", "Bilal")]
    STATUS_CHOICES = [("terjadwal", "Terjadwal"), ("pengganti", "Pengganti"), ("berhalangan", "Berhalangan")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="rawatib")
    tanggal = models.DateField("Tanggal")
    sholat = models.CharField("Waktu Sholat", max_length=20, choices=SHOLAT_CHOICES)
    sebagai = models.CharField("Sebagai", max_length=20, choices=PERAN_CHOICES, default="imam")
    officer = models.ForeignKey(OfficerProfile, on_delete=models.PROTECT, related_name="jadwal_rawatib")
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="terjadwal")
    catatan = models.TextField("Catatan", blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="rawatib_dibuat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Jadwal Rawatib"
        verbose_name_plural = "Jadwal Rawatib"
        ordering = ["tanggal", "sholat", "sebagai"]
        indexes = [models.Index(fields=["masjid", "tanggal"])]
        constraints = [
            models.UniqueConstraint(fields=["masjid", "tanggal", "sholat", "sebagai"], name="unique_rawatib_slot"),
        ]

    def __str__(self):
        return f"{self.tanggal} {self.get_sholat_display()} - {self.get_sebagai_display()} ({self.officer.nama})"


class AvailabilityReport(models.Model):
    STATUS_CHOICES = [("menunggu", "Menunggu"), ("diterima", "Diterima"), ("ditolak", "Ditolak")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="laporan_berhalangan")
    officer = models.ForeignKey(OfficerProfile, on_delete=models.CASCADE, related_name="laporan_berhalangan")
    jadwal = models.ForeignKey(RawatibSchedule, on_delete=models.SET_NULL, null=True, blank=True, related_name="laporan_berhalangan")
    tanggal = models.DateField("Tanggal")
    waktu = models.CharField("Waktu Sholat", max_length=20, choices=RawatibSchedule.SHOLAT_CHOICES, blank=True)
    alasan = models.TextField("Alasan", blank=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="menunggu")
    pengganti = models.ForeignKey(OfficerProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="menjadi_pengganti")
    ditangani_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="menangani_laporan")
    catatan_pengurus = models.TextField("Catatan Pengurus", blank=True)
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Laporan Berhalangan"
        verbose_name_plural = "Laporan Berhalangan"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Berhalangan {self.officer.nama} {self.tanggal} {self.waktu}"


class ImamRotation(models.Model):
    """Daftar imam tetap yang bertugas bergiliran pada 5 waktu sholat."""

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="rotasi_imam")
    imam = models.ForeignKey(OfficerProfile, on_delete=models.CASCADE, related_name="rotasi_imam")
    urutan = models.PositiveSmallIntegerField("Urutan")

    class Meta:
        verbose_name = "Rotasi Imam Harian"
        verbose_name_plural = "Rotasi Imam Harian"
        unique_together = [["masjid", "urutan"], ["masjid", "imam"]]
        ordering = ["urutan"]

    def __str__(self):
        return f"{self.urutan + 1}. {self.imam.nama}"


class ImamRotationConfig(models.Model):
    masjid = models.OneToOneField(Masjid, on_delete=models.CASCADE, related_name="rotasi_imam_config")
    mulai = models.DateField("Mulai berlaku", default=date.today)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Pengaturan Rotasi Imam"
        verbose_name_plural = "Pengaturan Rotasi Imam"

    def __str__(self):
        return f"Rotasi imam {self.masjid.nama} mulai {self.mulai:%d/%m/%Y}"


class ImamRuleConfig(models.Model):
    """Aturan penjadwalan imam sesuai spesifikasi_jadwal_imam.md.

    tetap: {"Dzuhur": officer_id, "Ashar": ..., "Maghrib": ..., "Isya": ...}
    malam_jumat: {"ganjil": officer_id, "genap": officer_id}
    subuh_pola: 5 x 7 (pekan I-V x Senin-Minggu) berisi officer_id atau null
    """

    masjid = models.OneToOneField(Masjid, on_delete=models.CASCADE, related_name="aturan_imam")
    tetap = models.JSONField("Jadwal tetap", default=dict, blank=True)
    malam_jumat = models.JSONField("Malam Jumat", default=dict, blank=True)
    subuh_pola = models.JSONField("Pola rotasi Subuh", default=list, blank=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Pengaturan Aturan Imam"
        verbose_name_plural = "Pengaturan Aturan Imam"

    def __str__(self):
        return f"Aturan imam {self.masjid.nama}"


class ImamOverrideLog(models.Model):
    """Override per tanggal & waktu: konfirmasi hadir, badal, atau badal darurat."""

    WAKTU_CHOICES = [
        ("subuh", "Subuh"),
        ("dzuhur", "Dzuhur"),
        ("ashar", "Ashar"),
        ("maghrib", "Maghrib"),
        ("isya", "Isya"),
    ]
    STATUS_CHOICES = [
        ("hadir", "Hadir"),
        ("menunggu_badal", "Menunggu Badal"),
        ("digantikan", "Digantikan"),
        ("darurat", "Darurat"),
    ]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="imam_override")
    tanggal = models.DateField("Tanggal")
    waktu = models.CharField("Waktu Shalat", max_length=10, choices=WAKTU_CHOICES)
    imam_utama = models.ForeignKey(OfficerProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="override_utama")
    imam_badal = models.ForeignKey(OfficerProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="override_badal")
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="menunggu_badal")
    alasan = models.TextField("Alasan", blank=True)
    waktu_lapor = models.DateTimeField("Waktu Lapor", null=True, blank=True)
    dilaporkan_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="badal_dilaporkan")
    dicatat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="badal_dicatat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Override Imam"
        verbose_name_plural = "Override Imam"
        ordering = ["-tanggal", "-updated_at"]
        unique_together = [["masjid", "tanggal", "waktu"]]
        indexes = [models.Index(fields=["masjid", "tanggal"])]

    def __str__(self):
        return f"{self.tanggal} {self.get_waktu_display()} - {self.get_status_display()}"


class FridaySchedule(models.Model):
    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="jadwal_jumat")
    tanggal = models.DateField("Tanggal Jumat")
    imam = models.ForeignKey(OfficerProfile, on_delete=models.PROTECT, null=True, blank=True, related_name="imam_jumat")
    khotib = models.ForeignKey(OfficerProfile, on_delete=models.PROTECT, null=True, blank=True, related_name="khotib_jumat")
    muadzin = models.ForeignKey(OfficerProfile, on_delete=models.PROTECT, null=True, blank=True, related_name="muadzin_jumat")
    catatan = models.CharField("Catatan", max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="jumat_dibuat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Jadwal Jumat"
        verbose_name_plural = "Jadwal Jumat"
        unique_together = [["masjid", "tanggal"]]
        ordering = ["-tanggal"]

    def __str__(self):
        return f"Jumat {self.tanggal:%d/%m/%Y}"


class Khutbah(models.Model):
    STATUS_CHOICES = [("draft", "Draft"), ("terbit", "Terbit")]
    KATEGORI_CHOICES = [("jumat", "Khutbah Jum'at"), ("ied", "Khutbah Ied"), ("lainnya", "Lainnya")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="khutbah")
    judul = models.CharField("Judul", max_length=200)
    penyusun = models.CharField("Penyusun", max_length=150)
    tanggal = models.DateField("Tanggal")
    kategori = models.CharField("Kategori", max_length=20, choices=KATEGORI_CHOICES, default="jumat")
    isi_arab = models.TextField("Isi Arab (RTL)", blank=True)
    isi_indonesia = models.TextField("Isi Indonesia", blank=True)
    isi_blok = models.JSONField("Isi Naskah (blok)", default=list, blank=True)
    lampiran = models.FileField("Lampiran", upload_to="khutbah/lampiran/", null=True, blank=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="draft")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="khutbah_dibuat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Naskah Khutbah"
        verbose_name_plural = "Naskah Khutbah"
        ordering = ["-tanggal"]
        indexes = [models.Index(fields=["masjid", "status", "kategori"])]

    def __str__(self):
        return f"{self.judul} ({self.tanggal})"

    @property
    def blocks(self):
        """Daftar blok naskah (fallback dari isi_arab/isi_indonesia lama bila isi_blok kosong)."""
        from .khutbah_blocks import normalize_blocks, blocks_from_legacy

        if self.isi_blok:
            return normalize_blocks(self.isi_blok)
        return blocks_from_legacy(self.isi_arab, self.isi_indonesia)

    @property
    def baca_menit(self):
        from .khutbah_blocks import baca_menit

        return baca_menit(self.blocks)

    @property
    def kategori_label(self):
        return dict(self.KATEGORI_CHOICES).get(self.kategori, "Khutbah")


class HargaEmasHarian(models.Model):
    """Harga emas 24k per gram (IDR) untuk acuan nisab zakat.

    Diisi oleh management command sync_harga_emas (API/scraping) atau seed_harga_emas (demo).
    Nisab = rata-rata harga pada 3 bulan kalender sebelum bulan berjalan x 85 gram.
    """

    tanggal = models.DateField("Tanggal", unique=True)
    harga_per_gram = models.PositiveBigIntegerField("Harga per gram (Rp)")
    sumber = models.CharField("Sumber", max_length=100, blank=True)
    diambil_pada = models.DateTimeField("Diambil pada", auto_now=True)

    class Meta:
        verbose_name = "Harga Emas Harian"
        verbose_name_plural = "Harga Emas Harian"
        ordering = ["-tanggal"]

    def __str__(self):
        return f"{self.tanggal} - Rp {self.harga_per_gram:,}".replace(",", ".")


class KajianEvent(models.Model):
    STATUS_CHOICES = [("draft", "Draft"), ("terbit", "Publish")]
    KATEGORI_CHOICES = [("fiqih", "Kajian Fiqih"), ("doa", "Do'a-Do'a"), ("lainnya", "Lainnya")]
    PENGULANGAN_CHOICES = [("none", "Tidak Berulang"), ("mingguan", "Mingguan"), ("bulanan", "Bulanan")]

    masjid = models.ForeignKey(Masjid, on_delete=models.CASCADE, related_name="kajian")
    judul = models.CharField("Judul", max_length=200)
    pemateri = models.CharField("Ustadz/Pemateri", max_length=150)
    mulai = models.DateTimeField("Mulai")
    selesai = models.DateTimeField("Selesai", null=True, blank=True)
    lokasi = models.CharField("Lokasi/Aula", max_length=150)
    kategori = models.CharField("Kategori", max_length=20, choices=KATEGORI_CHOICES, default="fiqih")
    deskripsi = models.TextField("Deskripsi", blank=True)
    isi_blok = models.JSONField("Isi Naskah (blok)", default=list, blank=True)
    pengulangan = models.CharField("Pengulangan", max_length=20, choices=PENGULANGAN_CHOICES, default="none")
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="draft")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="kajian_dibuat")
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        verbose_name = "Naskah Kajian"
        verbose_name_plural = "Naskah Kajian"
        ordering = ["-mulai"]
        indexes = [models.Index(fields=["masjid", "status", "kategori"])]

    def __str__(self):
        return f"{self.judul} ({self.mulai:%d/%m/%Y})"

    @property
    def blocks(self):
        """Daftar blok naskah (fallback dari deskripsi lama bila isi_blok kosong)."""
        from .khutbah_blocks import normalize_blocks, blocks_from_legacy

        if self.isi_blok:
            return normalize_blocks(self.isi_blok)
        return blocks_from_legacy("", self.deskripsi)

    @property
    def baca_menit(self):
        from .khutbah_blocks import baca_menit

        return baca_menit(self.blocks)

    @property
    def kategori_label(self):
        return dict(self.KATEGORI_CHOICES).get(self.kategori, "Kajian")
