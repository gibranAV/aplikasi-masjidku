from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from accounts.decorators import platform_admin_required
from accounts.models import Role
from accounts.permissions import FULL
from finance.models import AuditLog, Transaction
from mosques.forms import MasjidForm
from mosques.models import Masjid, MasjidUnit, Membership

User = get_user_model()


def _audit(user, aksi, objek="", objek_id="", ringkasan="", request=None, masjid=None):
    ip = None
    if request is not None:
        fwd = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")
    AuditLog.objects.create(user=user, masjid=masjid, aksi=aksi, objek=objek, objek_id=str(objek_id or ""), ringkasan=ringkasan, ip=ip)


@platform_admin_required
def dashboard(request):
    stats = {
        "masjid_total": Masjid.objects.count(),
        "masjid_aktif": Masjid.objects.filter(status="aktif").count(),
        "masjid_suspend": Masjid.objects.filter(status="suspend").count(),
        "users_total": User.objects.count(),
        "users_aktif": User.objects.filter(is_active=True).count(),
        "memberships": Membership.objects.filter(status="aktif").count(),
        "transactions": Transaction.objects.filter(is_void=False).count(),
        "volume": Transaction.objects.filter(is_void=False).aggregate(v=Sum("nominal"))["v"] or 0,
    }
    recent_logs = AuditLog.objects.select_related("user", "masjid")[:10]
    recent_masjids = Masjid.objects.annotate(jumlah_anggota=Count("anggota")).order_by("-created_at")[:5]
    return render(request, "platforms/dashboard.html", {
        "stats": stats, "recent_logs": recent_logs, "recent_masjids": recent_masjids,
    })


@platform_admin_required
def mosque_list(request):
    q = request.GET.get("q", "").strip()
    qs = Masjid.objects.annotate(jumlah_anggota=Count("anggota")).order_by("nama")
    if q:
        qs = qs.filter(Q(nama__icontains=q) | Q(slug__icontains=q) | Q(kota__icontains=q))
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    return render(request, "platforms/mosque_list.html", {"page": page, "q": q, "total": qs.count()})


@platform_admin_required
def mosque_create(request):
    if request.method == "POST":
        form = MasjidForm(request.POST, request.FILES)
        admin_nama = request.POST.get("admin_nama", "").strip()
        admin_email = request.POST.get("admin_email", "").strip().lower()
        admin_password = request.POST.get("admin_password", "")
        errors = []
        if not admin_nama:
            errors.append("Nama admin pertama wajib diisi.")
        if not admin_email:
            errors.append("Email admin pertama wajib diisi.")
        if not admin_password:
            errors.append("Kata sandi admin pertama wajib diisi oleh superadmin.")
        if form.is_valid() and not errors:
            masjid = form.save()
            MasjidUnit.objects.create(masjid=masjid, nama="Badan Wakaf", deskripsi="Unit wakaf default milik masjid")
            # Kategori dana default (masjid & wakaf) agar transaksi bisa langsung dicatat.
            from finance.models import FundCategory
            for _nama, _jenis in [
                ("Infaq Jumat", "donasi"), ("Infaq Kotak", "donasi"), ("Zakat", "donasi"),
                ("Shodaqoh", "donasi"), ("Wakaf", "donasi"), ("Qurban", "donasi"),
                ("Donasi Umum", "donasi"), ("Operasional", "operasional"),
                ("Renovasi", "operasional"), ("Lain-lain", "lainnya"),
            ]:
                FundCategory.objects.get_or_create(
                    masjid=masjid, scope="masjid", nama=_nama, defaults={"jenis": _jenis}
                )
            for _nama, _jenis in [
                ("Wakaf Uang", "donasi"), ("Wakaf Produktif", "donasi"),
                ("Penyaluran Wakaf", "operasional"), ("Operasional Wakaf", "operasional"),
                ("Lain-lain Wakaf", "lainnya"),
            ]:
                FundCategory.objects.get_or_create(
                    masjid=masjid, scope="wakaf", nama=_nama, defaults={"jenis": _jenis}
                )
            user = User.objects.filter(email=admin_email).first()
            if not user:
                user = User.objects.create_user(
                    email=admin_email, password=admin_password, nama=admin_nama,
                    is_active=True, email_verified=True,
                )
            else:
                user.nama = admin_nama
                user.set_password(admin_password)
                user.is_active = True
                user.email_verified = True
                user.save()
            membership, _ = Membership.objects.get_or_create(
                masjid=masjid, user=user, defaults={"peran": Role.KETUA_DKM, "status": "aktif", "undangan_diterima": True}
            )
            if not membership.undangan_diterima or membership.status != "aktif":
                membership.peran = Role.KETUA_DKM
                membership.status = "aktif"
                membership.undangan_diterima = True
                membership.save(update_fields=["peran", "status", "undangan_diterima", "tanggal_diubah"])
            _audit(request.user, "masjid_created", "Masjid", masjid.pk, f"Masjid {masjid.nama} dibuat", request, masjid)
            _audit(request.user, "staff_created", "Membership", membership.pk,
                   f"Admin pertama {admin_email} (password ditetapkan superadmin)", request, masjid)
            messages.success(
                request,
                f"Masjid {masjid.nama} dibuat. Akun admin pertama: {admin_email} / kata sandi yang Anda tetapkan. "
                "Sampaikan kredensial ini secara langsung kepada admin.",
            )
            return redirect("platforms:mosque_detail", pk=masjid.pk)
        for e in errors:
            messages.error(request, e)
    else:
        form = MasjidForm()
    return render(request, "platforms/mosque_form.html", {"form": form})


@platform_admin_required
def mosque_detail(request, pk):
    masjid = get_object_or_404(Masjid, pk=pk)
    anggota = masjid.anggota.select_related("user").all()
    summary = {
        "masuk": Transaction.objects.filter(masjid=masjid, jenis="masuk", is_void=False).aggregate(v=Sum("nominal"))["v"] or 0,
        "keluar": Transaction.objects.filter(masjid=masjid, jenis="keluar", is_void=False).aggregate(v=Sum("nominal"))["v"] or 0,
        "jumlah": Transaction.objects.filter(masjid=masjid, is_void=False).count(),
    }
    return render(request, "platforms/mosque_detail.html", {"masjid": masjid, "anggota": anggota, "summary": summary})


@platform_admin_required
def mosque_settings(request, pk):
    """Superadmin mengubah pengaturan masjid (profil, koordinat, zona waktu, status)."""
    from mosques.forms import MasjidForm

    masjid = get_object_or_404(Masjid, pk=pk)
    if request.method == "POST":
        form = MasjidForm(request.POST, request.FILES, instance=masjid)
        if form.is_valid():
            form.save()
            _audit(request.user, "masjid_settings_updated", "Masjid", masjid.pk,
                   f"Pengaturan masjid diubah: {masjid.nama}", request, masjid)
            messages.success(request, f"Pengaturan {masjid.nama} disimpan.")
            return redirect("platforms:mosque_settings", pk=masjid.pk)
        messages.error(request, "Periksa kembali isian pengaturan masjid.")
    else:
        form = MasjidForm(instance=masjid)
    return render(request, "platforms/mosque_settings.html", {"masjid": masjid, "form": form})


@platform_admin_required
def mosque_toggle(request, pk):
    masjid = get_object_or_404(Masjid, pk=pk)
    masjid.status = "suspend" if masjid.status == "aktif" else "aktif"
    masjid.save(update_fields=["status"])
    _audit(request.user, "masjid_status_changed", "Masjid", masjid.pk, f"Status {masjid.nama} -> {masjid.get_status_display()}", request, masjid)
    messages.success(request, f"Status {masjid.nama} diubah menjadi {masjid.get_status_display()}.")
    return redirect("platforms:mosque_detail", pk=pk)


@platform_admin_required
def mosque_admins(request, pk):
    masjid = get_object_or_404(Masjid, pk=pk)
    admins = masjid.anggota.filter(peran=Role.KETUA_DKM).select_related("user")
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add":
            user_id = request.POST.get("user_id")
            if user_id:
                user = User.objects.filter(pk=user_id).first()
                if user:
                    m, _ = Membership.objects.update_or_create(
                        user=user, masjid=masjid,
                        defaults={"peran": Role.KETUA_DKM, "status": "aktif", "undangan_diterima": True},
                    )
                    _audit(request.user, "admin_added", "Membership", m.pk, f"Admin ditunjuk: {user.email}", request, masjid)
                    messages.success(request, f"{user.nama} dijadikan admin {masjid.nama}.")
        elif action == "remove":
            membership_id = request.POST.get("membership_id")
            membership = masjid.anggota.filter(pk=membership_id, peran=Role.KETUA_DKM).exclude(user=request.user).select_related("user").first()
            if membership:
                email = membership.user.email
                membership.delete()
                _audit(request.user, "admin_removed", "Membership", membership_id, f"Admin dilepas: {email}", request, masjid)
                messages.success(request, f"{email} dilepas dari admin.")
        return redirect("platforms:mosque_admins", pk=pk)
    return render(request, "platforms/mosque_admins.html", {
        "masjid": masjid, "admins": admins,
        "users": User.objects.filter(is_active=True).order_by("nama"),
    })


@platform_admin_required
def users(request):
    q = request.GET.get("q", "").strip()
    qs = User.objects.annotate(jumlah_masjid=Count("memberships")).order_by("nama")
    if q:
        qs = qs.filter(Q(nama__icontains=q) | Q(email__icontains=q))
    paginator = Paginator(qs, 25)
    page = paginator.get_page(request.GET.get("page"))
    from accounts.forms import StaffAccountCreateForm
    form = StaffAccountCreateForm()
    return render(request, "platforms/users.html", {"page": page, "q": q, "form": form})


@platform_admin_required
def user_create(request):
    """Superadmin membuat akun pengurus/petugas; email & password ditetapkan superadmin."""
    from accounts.forms import StaffAccountCreateForm

    if request.method != "POST":
        return redirect("platforms:users")
    form = StaffAccountCreateForm(request.POST)
    if not form.is_valid():
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            from django.http import JsonResponse
            return JsonResponse({"ok": False, "errors": form.errors}, status=400)
        for field, errs in form.errors.items():
            for e in errs:
                messages.error(request, f"{form.fields[field].label if field in form.fields else field}: {e}")
        return redirect("platforms:users")
    data = form.cleaned_data
    user = User.objects.create_user(
        email=data["email"], password=data["password1"], nama=data["nama"],
        is_active=bool(data.get("is_active")), email_verified=True,
    )
    Membership.objects.create(
        user=user, masjid=data["masjid"], peran=data["peran"],
        status="aktif" if data.get("is_active") else "tidak_aktif", undangan_diterima=True,
    )
    _audit(request.user, "staff_created", "User", user.pk,
           f"Akun {data['peran']} dibuat superadmin: {user.email} ({data['masjid'].nama})", request, data["masjid"])
    messages.success(request, f"Akun {user.email} dibuat sebagai {dict(Role.choices).get(data['peran'])}. "
                               "Sampaikan email & kata sandi kepada yang bersangkutan.")
    return redirect("platforms:users")


@platform_admin_required
def user_set_password(request, pk):
    """Superadmin mereset kata sandi akun mana pun (termasuk akun pengurus/petugas)."""
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    target = get_object_or_404(User, pk=pk)
    if request.method != "POST":
        return redirect("platforms:users")
    password = request.POST.get("password", "")
    try:
        validate_password(password, target)
    except DjangoValidationError as exc:
        messages.error(request, " ".join(exc.messages))
        return redirect("platforms:users")
    target.set_password(password)
    target.save(update_fields=["password"])
    _audit(request.user, "password_reset_by_admin", "User", target.pk, f"Kata sandi diatur ulang: {target.email}", request)
    messages.success(request, f"Kata sandi {target.email} diatur ulang oleh superadmin.")
    return redirect("platforms:users")


@platform_admin_required
def user_toggle(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, "Tidak dapat menonaktifkan akun sendiri.")
        return redirect("platforms:users")
    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    _audit(request.user, "user_status_changed", "User", target.pk,
           f"Akun {target.email} -> {'aktif' if target.is_active else 'nonaktif'}", request)
    messages.success(request, f"Akun {target.email} {'diaktifkan' if target.is_active else 'dinonaktifkan'}.")
    return redirect("platforms:users")


@platform_admin_required
def audit(request):
    qs = AuditLog.objects.select_related("user", "masjid")
    aksi = request.GET.get("aksi", "").strip()
    if aksi:
        qs = qs.filter(aksi=aksi)
    paginator = Paginator(qs, 50)
    page = paginator.get_page(request.GET.get("page"))
    return render(request, "platforms/audit.html", {"page": page, "aksi": aksi})


@platform_admin_required
def settings_view(request):
    from platforms.forms import PlatformSettingForm
    from platforms.models import PlatformSetting

    setting = PlatformSetting.current()
    if request.method == "POST":
        form = PlatformSettingForm(request.POST, instance=setting)
        if form.is_valid():
            form.save()
            messages.success(request, "Pengaturan platform disimpan.")
            return redirect("platforms:settings")
    else:
        form = PlatformSettingForm(instance=setting)
    return render(request, "platforms/settings.html", {"form": form})


# Label modul agar editor matriks mudah dibaca.
PERM_LABELS = {
    "mosque.edit_profile": "Edit profil masjid",
    "mosque.manage_members": "Kelola pengurus",
    "mosque.announcements": "Pengumuman",
    "mosque.documents": "Arsip dokumen",
    "mosque.qurban": "Qurban",
    "mosque.certificates": "Sertifikat",
    "finance.summary": "Ringkasan keuangan",
    "finance.transactions": "Transaksi keuangan",
    "finance.reports": "Laporan keuangan",
    "finance.categories": "Kategori keuangan",
    "finance.unit": "Unit keuangan",
    "finance_wakaf.transactions": "Transaksi wakaf",
    "finance_wakaf.reports": "Laporan wakaf",
    "finance_wakaf.categories": "Kategori wakaf",
    "finance_wakaf.unit": "Unit wakaf",
    "worship.officers": "Data petugas",
    "worship.schedules": "Jadwal sholat",
    "worship.report_unavailable": "Lapor berhalangan",
    "worship.availability_manage": "Kelola ketersediaan",
    "worship.khutbah": "Naskah khutbah",
    "worship.kajian": "Agenda kajian",
    "portal.manage": "Kelola portal jamaah",
}

PERM_GROUPS = {
    "mosque.edit_profile": "Masjid",
    "mosque.manage_members": "Masjid",
    "mosque.announcements": "Masjid",
    "mosque.documents": "Masjid",
    "mosque.qurban": "Masjid",
    "mosque.certificates": "Masjid",
    "portal.manage": "Masjid",
    "finance.summary": "Keuangan",
    "finance.transactions": "Keuangan",
    "finance.reports": "Keuangan",
    "finance.categories": "Keuangan",
    "finance.unit": "Keuangan",
    "finance_wakaf.transactions": "Wakaf",
    "finance_wakaf.reports": "Wakaf",
    "finance_wakaf.categories": "Wakaf",
    "finance_wakaf.unit": "Wakaf",
    "worship.officers": "Ibadah",
    "worship.schedules": "Ibadah",
    "worship.report_unavailable": "Ibadah",
    "worship.availability_manage": "Ibadah",
    "worship.khutbah": "Ibadah",
    "worship.kajian": "Ibadah",
}


@platform_admin_required
def permission_matrix(request):
    """Editor matriks izin per peran (superadmin). Simpan override ke RolePermission."""
    from accounts.models import Role, RolePermission
    from accounts.permissions import MATRIX

    # Daftar peran (tanpa platform_admin & nilai lama)
    exclude = {"admin_dkm", "pengurus_ibadah", "jamaah"}
    roles = [(v, l) for v, l in Role.choices if v not in exclude]
    perms = list(MATRIX.keys())

    if request.method == "POST":
        # Hapus override untuk peran yang dikirim, lalu simpan pilihan baru.
        role_sel = request.POST.get("role")
        if role_sel:
            RolePermission.objects.filter(peran=role_sel).delete()
            bulk = []
            for perm in perms:
                val = request.POST.get(f"perm_{perm}", "default")
                if val == "default":
                    continue
                bulk.append(RolePermission(peran=role_sel, permission=perm, level=val))
            RolePermission.objects.bulk_create(bulk, ignore_conflicts=True)
            _audit(request.user, "permission_matrix_updated", "RolePermission", 0,
                   f"Matriks izin diperbarui untuk peran {role_sel}", request)
            messages.success(request, f"Matriks izin untuk peran {dict(roles).get(role_sel, role_sel)} disimpan.")
            return redirect(f"{reverse('platforms:permission_matrix')}?role={role_sel}")

    # Peran aktif yang diedit
    active_role = request.GET.get("role") or (roles[0][0] if roles else "")
    override_map = {
        rp.permission: rp.level
        for rp in RolePermission.objects.filter(peran=active_role)
    }

    # Susun baris per grup
    rows = []
    for perm in perms:
        default_level = MATRIX.get(perm, {}).get(active_role)
        default_level = default_level or "none"
        rows.append({
            "key": perm,
            "label": PERM_LABELS.get(perm, perm),
            "group": PERM_GROUPS.get(perm, "Lainnya"),
            "default": default_level,
            "override": override_map.get(perm),
            "current": override_map.get(perm, default_level),
        })

    groups = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r)

    return render(request, "platforms/permission_matrix.html", {
        "roles": roles,
        "active_role": active_role,
        "active_role_label": dict(roles).get(active_role, active_role),
        "groups": groups,
        "has_override": bool(override_map),
    })
