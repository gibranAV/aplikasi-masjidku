from django.urls import path

from . import views

app_name = "mosques_public"

urlpatterns = [
    path("", views.public_index, name="index"),
    path("<slug:slug>/", views.public_profile, name="profile"),
    path("<slug:slug>/jadwal/", views.public_jadwal, name="jadwal"),
    path("<slug:slug>/khutbah/", views.public_khutbah, name="khutbah"),
    path("<slug:slug>/khutbah/<int:pk>/", views.public_khutbah_detail, name="khutbah_detail"),
    path("<slug:slug>/kajian/", views.public_kajian, name="kajian"),
    path("<slug:slug>/kajian/<int:pk>/", views.public_kajian_detail, name="kajian_detail"),
]