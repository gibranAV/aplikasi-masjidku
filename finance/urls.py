from django.urls import path

from . import views

app_name = "finance"

urlpatterns = [
    path("", views.index, name="index"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("transaksi/", views.transaksi_list, name="transaksi_list"),
    path("transaksi/tambah/", views.transaksi_tambah, name="transaksi_tambah"),
    path("transaksi/<int:pk>/edit/", views.transaksi_edit, name="transaksi_edit"),
    path("transaksi/<int:pk>/void/", views.transaksi_void, name="transaksi_void"),
    path("pengaturan/", views.pengaturan, name="pengaturan"),
    path("kategori/", views.kategori_list, name="kategori_list"),
    path("kategori/tambah/", views.kategori_tambah, name="kategori_tambah"),
    path("laporan/", views.laporan, name="laporan"),
    path("laporan/cetak/", views.laporan_print, name="laporan_print"),
    path("laporan/export/<str:format>/", views.laporan_export, name="laporan_export"),
    path("dana/", views.dana_summary, name="dana_summary"),
    path("anggaran/", views.anggaran_list, name="anggaran_list"),
    path("anggaran/tambah/", views.anggaran_tambah, name="anggaran_tambah"),
    path("anggaran/<int:pk>/edit/", views.anggaran_edit, name="anggaran_edit"),
    path("unit/", views.unit_list, name="unit_list"),
    path("unit/tambah/", views.unit_tambah, name="unit_tambah"),
]
