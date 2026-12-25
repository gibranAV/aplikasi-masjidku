from django.conf import settings

from .models import Role
from .permissions import has_perm, template_perms


def tenant_context(request):
    masjid = getattr(request, "masjid", None)
    user = getattr(request, "user", None)
    perms = template_perms(user, masjid) if user and user.is_authenticated else {}

    nav = {
        "ibadah": False,
        "keuangan": False,
        "keuangan_masjid": False,
        "keuangan_wakaf": False,
        "wakaf": False,
        "masjid": False,
        "platform": False,
        "astronomi": False,
    }
    if user and user.is_authenticated:
        nav["ibadah"] = any(
            has_perm(user, p, masjid)
            for p in ("worship.schedules", "worship.officers", "worship.khutbah", "worship.kajian")
        )
        nav["keuangan_masjid"] = any(
            has_perm(user, p, masjid)
            for p in ("finance.transactions", "finance.reports", "finance.unit")
        )
        nav["keuangan_wakaf"] = any(
            has_perm(user, p, masjid)
            for p in ("finance_wakaf.transactions", "finance_wakaf.reports", "finance_wakaf.unit")
        )
        nav["keuangan"] = nav["keuangan_masjid"] or nav["keuangan_wakaf"]
        # Alias lama tetap tersedia untuk template/consumer yang belum diperbarui.
        nav["wakaf"] = nav["keuangan_wakaf"]
        nav["masjid"] = masjid is not None
        nav["platform"] = bool(getattr(user, "is_platform_admin", False))
        # Astronomi tersedia bagi anggota masjid yang aktif (tidak butuh izin khusus).
        nav["astronomi"] = masjid is not None

    return {
        "active_masjid": masjid,
        "active_membership": getattr(request, "membership", None),
        "user_memberships": getattr(request, "memberships", []),
        "user_role": getattr(request, "user_role", None),
        "perms": perms,
        "nav": nav,
        "SITE_NAME": settings.SITE_NAME,
        "ROLE_LABELS": dict(Role.choices),
        "is_platform_admin": bool(user and user.is_authenticated and user.is_platform_admin),
    }
