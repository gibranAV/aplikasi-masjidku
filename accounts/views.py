from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .forms import (
    AccountForm,
    AccountPasswordForm,
    LoginForm,
    PasswordResetConfirmForm,
    PasswordResetRequestForm,
    RegisterJamaahForm,
)
from .models import LoginAttempt, PasswordResetToken, Role, User
from .permissions import permission_level
from mosques.forms import MasjidSettingsForm

RATE_LIMIT_MAX = 5
RATE_LIMIT_WINDOW_MINUTES = 15


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _is_rate_limited(email, ip):
    since = timezone.now() - timedelta(minutes=RATE_LIMIT_WINDOW_MINUTES)
    failures = LoginAttempt.objects.filter(
        created_at__gte=since, success=False
    ).filter(Q(email=email) | Q(ip=ip))
    return failures.count() >= RATE_LIMIT_MAX


def _log_attempt(email, ip, success):
    LoginAttempt.objects.create(email=email or "", ip=ip, success=success)


def _audit(user, aksi, objek="", objek_id="", ringkasan="", request=None, masjid=None):
    from finance.models import AuditLog

    AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        masjid=masjid,
        aksi=aksi,
        objek=objek,
        objek_id=str(objek_id or ""),
        ringkasan=ringkasan,
        ip=_client_ip(request) if request else None,
    )


def landing(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    from mosques.models import Masjid, Membership

    stat_masjid = Masjid.objects.filter(status="aktif").count()
    stat_anggota = Membership.objects.filter(status="aktif").count()
    return render(request, "accounts/landing.html", {
        "stat_masjid": stat_masjid,
        "stat_anggota": stat_anggota,
    })


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        password = form.cleaned_data["password"]
        ip = _client_ip(request)
        if _is_rate_limited(email, ip):
            form.add_error(None, "Terlalu banyak percobaan login. Coba lagi dalam 15 menit.")
        else:
            user = authenticate(request, username=email, password=password)
            if user is not None:
                if not user.is_active:
                    _log_attempt(email, ip, False)
                    form.add_error(None, "Akun Anda dinonaktifkan. Hubungi admin masjid atau superadmin.")
                else:
                    _log_attempt(email, ip, True)
                    login(request, user)
                    if not form.cleaned_data.get("remember"):
                        request.session.set_expiry(0)
                    _audit(user, "login", objek="User", objek_id=str(user.pk), ringkasan="Login berhasil", request=request)
                    next_url = request.GET.get("next") or request.POST.get("next")
                    return redirect(next_url or "dashboard:home")
            else:
                _log_attempt(email, ip, False)
                form.add_error(None, "Email atau kata sandi salah.")
    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_http_methods(["GET", "POST"])
def register_jamaah(request):
    """Pendaftaran mandiri hanya untuk jamaah/pengunjung.

    Akun pengurus & petugas tidak dapat mendaftar sendiri; superadmin yang membuat
    akun beserta username dan password-nya.
    """
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    form = RegisterJamaahForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        from mosques.models import Membership

        data = form.cleaned_data
        user = User.objects.create_user(
            email=data["email"], password=data["password1"], nama=data["nama"],
            email_verified=True, is_active=True,
        )
        Membership.objects.create(
            user=user, masjid=data["masjid"], peran=Role.JAMAAH,
            status="aktif", undangan_diterima=True,
        )
        _audit(user, "register_jamaah", objek="User", objek_id=str(user.pk),
               ringkasan=f"Daftar sebagai jamaah {data['masjid'].nama}", request=request, masjid=data["masjid"])
        login(request, user)
        _audit(user, "login", objek="User", objek_id=str(user.pk), ringkasan="Login setelah daftar", request=request)
        messages.success(
            request,
            "Akun jamaah berhasil dibuat. Anda dapat melihat jadwal sholat, jadwal Jumat, pengumuman, "
            "khutbah, dan kajian (hanya baca).",
        )
        return redirect("dashboard:home")
    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["POST", "GET"])
def logout_view(request):
    if request.user.is_authenticated:
        _audit(request.user, "logout", objek="User", objek_id=str(request.user.pk), ringkasan="Logout", request=request)
    logout(request)
    return redirect("accounts:login")


def password_reset_request(request):
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            PasswordResetToken.objects.filter(user=user, expires_at__lte=timezone.now()).delete()
            token = PasswordResetToken.objects.create(user=user)
            link = request.build_absolute_uri(f"/auth/reset/{token.token}/")
            send_mail(
                f"Reset kata sandi {settings.SITE_NAME}",
                f"Halo {user.nama},\n\nKlik tautan berikut untuk mengatur ulang kata sandi Anda (berlaku 2 jam):\n{link}\n\nJika Anda tidak meminta reset, abaikan email ini.",
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )
            _audit(user, "password_reset_request", objek="User", objek_id=str(user.pk), ringkasan="Permintaan reset sandi", request=request)
        messages.success(request, "Jika email terdaftar, tautan reset kata sandi telah dikirim.")
        return redirect("accounts:login")
    return render(request, "accounts/password_reset.html", {"form": form})


def password_reset_confirm(request, token):
    reset_token = PasswordResetToken.objects.filter(token=token, expires_at__gt=timezone.now()).select_related("user").first()
    if not reset_token:
        messages.error(request, "Tautan reset tidak valid atau sudah kedaluwarsa.")
        return redirect("accounts:password_reset")
    form = PasswordResetConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = reset_token.user
        user.set_password(form.cleaned_data["password1"])
        user.save()
        reset_token.delete()
        _audit(user, "password_reset", objek="User", objek_id=str(user.pk), ringkasan="Kata sandi direset", request=request)
        messages.success(request, "Kata sandi berhasil diubah. Silakan masuk.")
        return redirect("accounts:login")
    return render(request, "accounts/password_reset_confirm.html", {"form": form})


@login_required
def no_access(request):
    return render(request, "accounts/no_access.html", status=403)


@login_required
def account_view(request):
    return render(request, "accounts/account.html")


@login_required
def account_profile(request):
    user = request.user
    if request.method == "POST":
        form = AccountForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil akun diperbarui.")
            return redirect("accounts:account")
    else:
        form = AccountForm(instance=user)
    return render(request, "accounts/account_profile.html", {"form": form})


@login_required
def account_security(request):
    user = request.user
    if request.method == "POST":
        form = AccountPasswordForm(user, request.POST)
        if form.is_valid():
            user.set_password(form.cleaned_data["password1"])
            user.save()
            update_session_auth_hash(request, user)
            _audit(user, "password_change", objek="User", objek_id=str(user.pk), ringkasan="Kata sandi diubah", request=request)
            messages.success(request, "Kata sandi berhasil diubah.")
            return redirect("accounts:account")
    else:
        form = AccountPasswordForm(user)
    return render(request, "accounts/account_security.html", {"form": form})


@login_required
def account_settings(request):
    masjid = getattr(request, "masjid", None)
    if masjid is None:
        messages.error(request, "Tidak ada masjid aktif untuk diatur.")
        return redirect("accounts:account")
    if permission_level(request.user, "mosque.edit_profile", masjid) != "full":
        raise PermissionDenied("Anda tidak punya izin mengubah pengaturan masjid.")
    if request.method == "POST":
        form = MasjidSettingsForm(request.POST, instance=masjid)
        if form.is_valid():
            form.save()
            messages.success(request, "Pengaturan masjid disimpan.")
            return redirect("accounts:account_settings")
    else:
        form = MasjidSettingsForm(instance=masjid)
    return render(request, "accounts/account_settings.html", {"form": form, "masjid": masjid})


@login_required
def account_about(request):
    return render(request, "accounts/account_about.html")
