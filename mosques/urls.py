from django.urls import path

from . import views

app_name = "mosques"

urlpatterns = [
    path("", views.list_masjids, name="list"),
    path("m/<slug:slug>/", views.detail_masjid, name="detail"),
    path("m/<slug:slug>/edit/", views.edit_masjid, name="edit"),
    path("m/<slug:slug>/galeri/", views.gallery_manage, name="gallery"),
    path("m/<slug:slug>/pengurus/", views.members, name="members"),
    path("m/<slug:slug>/unit/", views.units, name="units"),
    path("m/<slug:slug>/pengumuman/", views.announcements, name="announcements"),
    path("m/<slug:slug>/pengumuman/tambah/", views.announcements_add, name="announcements_add"),
    path("m/<slug:slug>/arsip/", views.archive, name="archive"),
    path("m/<slug:slug>/arsip/tambah/", views.archive_add, name="archive_add"),
]
