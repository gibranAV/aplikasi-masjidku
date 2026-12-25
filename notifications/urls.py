from django.urls import path

from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.center, name="center"),
    path("pengaturan/", views.settings_view, name="settings"),
    path("<int:pk>/baca/", views.mark_read, name="mark_read"),
    path("baca-semua/", views.mark_all_read, name="mark_all_read"),
    path("push/daftar/", views.push_subscribe, name="push_subscribe"),
]
