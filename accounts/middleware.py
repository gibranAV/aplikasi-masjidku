from django.conf import settings
from django.shortcuts import redirect


class TenantMiddleware:
    """Menentukan tenant aktif (request.masjid) dari sesi. Semua view tenant wajib memakai request.masjid."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.masjid = None
        request.membership = None
        request.memberships = []
        request.masjid_id = None

        if request.user.is_authenticated:
            from mosques.models import Masjid, Membership

            memberships = list(
                request.user.memberships.select_related("masjid").filter(
                    status="aktif", masjid__status="aktif"
                )
            )
            request.memberships = memberships
            active_id = request.session.get("active_masjid_id")
            membership = None
            if active_id:
                membership = next((m for m in memberships if str(m.masjid_id) == str(active_id)), None)
            if membership is None and memberships:
                membership = memberships[0]
                request.session["active_masjid_id"] = membership.masjid_id

            if membership is not None:
                request.membership = membership
                request.masjid = membership.masjid
                request.masjid_id = membership.masjid_id
            elif request.user.is_platform_admin:
                masjid = None
                if active_id:
                    masjid = Masjid.objects.filter(pk=active_id).first()
                if masjid is None:
                    masjid = Masjid.objects.filter(status="aktif").order_by("id").first()
                    if masjid is not None:
                        request.session["active_masjid_id"] = masjid.pk
                if masjid is not None:
                    request.masjid = masjid
                    request.masjid_id = masjid.pk

            request.user._active_masjid = request.masjid

        response = self.get_response(request)
        return response


class RoleContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.user_role = None
        if request.user.is_authenticated:
            if getattr(request, "membership", None):
                request.user_role = request.membership.peran
            elif request.user.is_platform_admin:
                request.user_role = "platform_admin"
        return self.get_response(request)
