from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

# Define FULL here to break circular import
FULL = "full"
READ = "read"
OWN = "own"
SUMMARY = "summary"

# Matriks hak akses.
# peran lama (admin_dkm, pengurus_ibadah) tetap dipertahankan agar data & kode lama aman.
_PIMPINAN = ("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm")
_SEKRETARIAT = ("sekretaris",)
_SEKRE_ANGGOTA = ("anggota_sekretaris",)
_AGAMA = ("ketua_agama", "pengurus_ibadah")
_AGAMA_ANGGOTA = ("anggota_agama",)
_BENDAHARA = ("bendahara",)
_BENDAHARA_ANGGOTA = ("anggota_bendahara",)
_WAKAF = ("bendahara_wakaf",)
_PETUGAS = ("petugas_ibadah",)
_EDITOR = ("editor",)
_HUMAS = ("ketua_humas", "anggota_humas")


def _grant(full=(), read=(), own=()):
    """Bangun mapping peran -> level dari grup peran."""
    m = {}
    for r in full:
        m[r] = FULL
    for r in read:
        m.setdefault(r, READ)
    for r in own:
        m.setdefault(r, OWN)
    return m


MATRIX = {
    "mosque.edit_profile": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "sekretaris"),
    ),
    "mosque.manage_members": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm"),
    ),
    "mosque.announcements": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "sekretaris", "ketua_humas", "anggota_humas"),
        read=("bendahara", "anggota_bendahara", "ketua_agama", "anggota_agama", "pengurus_ibadah",
              "petugas_ibadah", "jamaah", "bendahara_wakaf", "anggota_sekretaris",
              "ketua_kaderisasi", "anggota_kaderisasi", "ketua_keamanan", "anggota_keamanan"),
    ),
    "finance.summary": _grant(full=("platform_admin",)),
    "finance.transactions": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara")),
    "finance.reports": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara"),
        read=("sekretaris", "anggota_bendahara", "anggota_sekretaris"),
    ),
    "finance.categories": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara")),
    "finance.unit": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara")),
    "finance_wakaf.transactions": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara_wakaf")),
    "finance_wakaf.reports": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara_wakaf")),
    "finance_wakaf.categories": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara_wakaf")),
    "finance_wakaf.unit": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara_wakaf")),
    "worship.officers": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "ketua_agama", "pengurus_ibadah")),
    "worship.schedules": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "ketua_agama", "pengurus_ibadah"),
        read=("sekretaris", "anggota_sekretaris", "jamaah", "ketua_humas", "anggota_humas",
              "anggota_agama"),
        own=("petugas_ibadah",),
    ),
    "worship.report_unavailable": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "ketua_agama", "pengurus_ibadah", "petugas_ibadah"),
    ),
    "worship.availability_manage": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "ketua_agama", "pengurus_ibadah"),
    ),
    "worship.khutbah": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "ketua_agama", "pengurus_ibadah", "editor"),
        read=("petugas_ibadah", "jamaah", "anggota_agama", "ketua_humas"),
    ),
    "worship.kajian": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "ketua_agama", "pengurus_ibadah", "editor"),
        read=("sekretaris", "petugas_ibadah", "jamaah", "anggota_agama", "ketua_humas", "anggota_humas",
              "ketua_kaderisasi", "anggota_kaderisasi"),
    ),
    "mosque.documents": _grant(
        full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "sekretaris"),
        read=("bendahara", "ketua_agama", "pengurus_ibadah", "anggota_sekretaris"),
    ),
    "mosque.qurban": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "bendahara", "sekretaris")),
    "mosque.certificates": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "sekretaris")),
    "portal.manage": _grant(full=("platform_admin", "ketua_dkm", "wakil_ketua", "admin_dkm", "sekretaris", "ketua_humas", "anggota_humas")),
}


def role_of(user, masjid):
    if not user.is_authenticated:
        return None
    if getattr(user, "is_platform_admin", False):
        return "platform_admin"
    if masjid is None:
        return None
    membership = user.memberships.filter(masjid=masjid, status="aktif").first()
    return membership.peran if membership else None


_NO_OVERRIDE = object()


def _override_level(role, permission):
    """Level dari override DB (RolePermission). _NO_OVERRIDE jika tak ada baris."""
    try:
        from accounts.models import RolePermission
        rp = RolePermission.objects.filter(peran=role, permission=permission).first()
        if rp is None:
            return _NO_OVERRIDE
        return None if rp.level == "none" else rp.level
    except Exception:
        return _NO_OVERRIDE


def permission_level(user, permission, masjid=None):
    if not user.is_authenticated:
        return None
    if getattr(user, "is_platform_admin", False):
        if permission in MATRIX:
            return FULL
        if permission.startswith("platform."):
            return FULL
        return None
    if masjid is None:
        masjid = getattr(user, "_active_masjid", None)
    role = role_of(user, masjid)
    if not role:
        return None
    # Override superadmin lebih diutamakan bila ada barisnya.
    override = _override_level(role, permission)
    if override is not _NO_OVERRIDE:
        return override
    return MATRIX.get(permission, {}).get(role)


def has_perm(user, permission, masjid=None):
    return permission_level(user, permission, masjid) is not None


def can_edit(user, permission, masjid=None):
    return permission_level(user, permission, masjid) == FULL


def has_full_or_read(user, permission, masjid=None):
    return permission_level(user, permission, masjid) in (FULL, READ)


def template_perms(user, masjid):
    """Hak akses berbentuk nested dict agar bisa dipakai di template, mis. perms.worship.schedules.edit.

    Jamaah (read-only): hanya menu non-fatal yang tampil; menu fatal (keuangan, petugas,
    aturan jadwal, pengurus, arsip, portal kelola) tidak masuk ke result.
    """
    if not user.is_authenticated:
        return {}
    result = {"is_platform_admin": bool(getattr(user, "is_platform_admin", False))}
    jamaah = (role_of(user, masjid) == "jamaah") if masjid else False
    fatal_prefixes = ("finance.", "finance_wakaf.", "portal.")
    fatal_keys = ("mosque.manage_members", "mosque.edit_profile", "mosque.documents",
                  "worship.officers", "worship.report_unavailable", "worship.availability_manage",
                  "mosque.qurban", "mosque.certificates")
    for key in MATRIX:
        level = permission_level(user, key, masjid)
        if jamaah and (key.startswith(fatal_prefixes) or key in fatal_keys):
            continue
        if jamaah and level == OWN:
            continue
        parts = key.split(".")
        node = result
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = {"view": level is not None, "edit": level == FULL}
    if jamaah:
        result.setdefault("worship", {})["schedules"] = {"view": True, "edit": False}
        result.setdefault("worship", {})["khutbah"] = {"view": True, "edit": False}
        result.setdefault("worship", {})["kajian"] = {"view": True, "edit": False}
        result.setdefault("mosque", {})["announcements"] = {"view": True, "edit": False}
    return result