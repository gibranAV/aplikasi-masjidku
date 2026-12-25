from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    path("", views.index, name="index"),
    path("m/<slug:slug>/wakaf/", views.public_wakaf, name="public_wakaf"),
    path("m/<slug:slug>/qurban/", views.public_qurban, name="public_qurban"),
    path("m/<slug:slug>/doa/", views.public_doa, name="public_doa"),
    path("m/<slug:slug>/kiblat/", views.public_kiblat, name="public_kiblat"),
    path("m/<slug:slug>/zakat/", views.public_zakat, name="public_zakat"),
    path("m/<slug:slug>/infaq/", views.public_infaq, name="public_infaq"),
    path("m/<slug:slug>/tasbih/", views.public_tasbih, name="public_tasbih"),
    path("verifikasi/<str:kode>/", views.public_sertifikat_verify, name="sertifikat_verify"),
    path("qurban/", views.manage_qurban, name="manage_qurban"),
    path("qurban/<int:pk>/status/", views.manage_qurban_status, name="manage_qurban_status"),
    path("sertifikat/", views.manage_certificates, name="manage_certificates"),
    path("sertifikat/tambah/", views.certificate_add, name="certificate_add"),
    path("sertifikat/<int:pk>/", views.certificate_detail, name="certificate_detail"),
    path("doa/", views.manage_doa, name="manage_doa"),
    path("doa/tambah/", views.doa_add, name="doa_add"),
]
