from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.landing, name="landing"),
    path("auth/login/", views.login_view, name="login"),
    path("auth/daftar/", views.register_jamaah, name="register"),
    path("auth/logout/", views.logout_view, name="logout"),
    path("auth/reset/", views.password_reset_request, name="password_reset"),
    path("auth/reset/<str:token>/", views.password_reset_confirm, name="password_reset_confirm"),
    path("akun/", views.account_view, name="account"),
    path("akun/profil/", views.account_profile, name="account_profile"),
    path("akun/keamanan/", views.account_security, name="account_security"),
    path("akun/pengaturan/", views.account_settings, name="account_settings"),
    path("akun/tentang/", views.account_about, name="account_about"),
    path("tanpa-akses/", views.no_access, name="no_access"),
]