from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .permissions import can_edit, has_perm


def tenant_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if getattr(request, "masjid", None) is None:
            if request.user.is_platform_admin:
                return redirect("platforms:mosque_list")
            return redirect("accounts:no_access")
        return view_func(request, *args, **kwargs)

    return _wrapped


def permission_required(permission, require_full=False):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            masjid = getattr(request, "masjid", None)
            if not has_perm(request.user, permission, masjid):
                raise PermissionDenied("Anda tidak memiliki akses ke fitur ini.")
            if require_full and not can_edit(request.user, permission, masjid):
                raise PermissionDenied("Peran Anda hanya dapat melihat data ini.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def permission_in(permissions, require_full=False):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            masjid = getattr(request, "masjid", None)
            if not any(has_perm(request.user, p, masjid) for p in permissions):
                raise PermissionDenied("Anda tidak memiliki akses ke fitur ini.")
            if require_full and not any(can_edit(request.user, p, masjid) for p in permissions):
                raise PermissionDenied("Peran Anda hanya dapat melihat data ini.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def platform_admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_platform_admin:
            raise PermissionDenied("Hanya superadmin platform yang dapat mengakses halaman ini.")
        return view_func(request, *args, **kwargs)

    return _wrapped
