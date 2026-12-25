from django.contrib import admin
from django.urls import path

from . import views

app_name = "platforms"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("masjid/", views.mosque_list, name="mosque_list"),
    path("masjid/buat/", views.mosque_create, name="mosque_create"),
    path("masjid/<int:pk>/", views.mosque_detail, name="mosque_detail"),
    path("masjid/<int:pk>/pengaturan/", views.mosque_settings, name="mosque_settings"),
    path("masjid/<int:pk>/toggle/", views.mosque_toggle, name="mosque_toggle"),
    path("masjid/<int:pk>/admin/", views.mosque_admins, name="mosque_admins"),
    path("pengguna/", views.users, name="users"),
    path("pengguna/buat/", views.user_create, name="user_create"),
    path("pengguna/<int:pk>/sandi/", views.user_set_password, name="user_set_password"),
    path("pengguna/<int:pk>/toggle/", views.user_toggle, name="user_toggle"),
    path("audit/", views.audit, name="audit"),
    path("izinkan/", views.permission_matrix, name="permission_matrix"),
    path("pengaturan/", views.settings_view, name="settings"),
]
