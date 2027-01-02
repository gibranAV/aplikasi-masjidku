from django.urls import path

from . import views

app_name = "astronomy"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("kalender/", views.kalender, name="kalender"),
    path("kiblat/", views.kiblat, name="kiblat"),
    path("hisab/", views.hisab, name="hisab"),
    path("hisab/desain/<int:versi>/", views.hisab_desain, name="hisab_desain"),
    path("hisab/diagram.png", views.hilal_chart, name="hilal_chart"),
    path("gerhana/", views.gerhana, name="gerhana"),
    path("pengaturan/", views.pengaturan, name="pengaturan"),
]
