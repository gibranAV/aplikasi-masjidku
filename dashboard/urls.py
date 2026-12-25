from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.home, name="home"),
    path("m/<slug:slug>/", views.masjid, name="masjid"),
    path("m/<slug:slug>/widget/", views.widget_settings, name="widget_settings"),
    path("m/<slug:slug>/status/", views.status_jadwal, name="status_jadwal"),
    path("masjid/profil/", views.masjid_profile_redirect, name="masjid_profile"),
    path("masjid/pengurus/", views.members_redirect, name="masjid_members"),
    path("masjid/pengumuman/", views.announcements_redirect, name="masjid_announcements"),
    path("masjid/arsip/", views.archive_redirect, name="masjid_archive"),
    path("keuangan/", views.keuangan_redirect, name="keuangan"),
    path("keuangan/laporan/", views.keuangan_laporan_redirect, name="keuangan_laporan"),
    path("keuangan/transaksi/", views.keuangan_transaksi_redirect, name="keuangan_transaksi"),
    path("keuangan/kategori/", views.keuangan_kategori_redirect, name="keuangan_kategori"),
    path("keuangan/unit/", views.keuangan_unit_redirect, name="keuangan_unit"),
    path("ibadah/", views.ibadah_redirect, name="ibadah"),
    path("ibadah/jadwal-sholat/", views.jadwal_sholat_redirect, name="jadwal_sholat"),
    path("ibadah/petugas/", views.petugas_redirect, name="petugas"),
    path("ibadah/rawatib/", views.rawatib_redirect, name="rawatib"),
    path("ibadah/berhalangan/", views.berhalangan_redirect, name="berhalangan"),
    path("ibadah/khutbah/", views.khutbah_redirect, name="khutbah"),
    path("ibadah/kajian/", views.kajian_redirect, name="kajian"),
    path("notifikasi/", views.notifikasi_redirect, name="notifikasi"),
]
