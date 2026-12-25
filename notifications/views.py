from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.contrib import messages

from .models import Notification, NotificationPreference, PushSubscription


@login_required
def center(request):
    qs = request.user.notifikasi.select_related("masjid").all()[:50]
    unread = request.user.notifikasi.filter(is_read=False).count()
    return render(request, "notifications/center.html", {"notifications": qs, "unread_count": unread})


@login_required
def settings_view(request):
    """Halaman pengaturan notifikasi (suara, waktu sholat, pengingat petugas)."""
    pref = NotificationPreference.get_for(request.user)
    if request.method == "POST":
        pref.notif_sholat = request.POST.get("notif_sholat") == "on"
        pref.suara_sholat = request.POST.get("suara_sholat") == "on"
        pref.notif_petugas = request.POST.get("notif_petugas") == "on"
        pref.suara_petugas = request.POST.get("suara_petugas") == "on"
        pref.notif_hadir = request.POST.get("notif_hadir") == "on"
        try:
            pref.menit_pengingat = int(request.POST.get("menit_pengingat") or 60)
        except (TypeError, ValueError):
            pref.menit_pengingat = 60
        if pref.menit_pengingat not in (30, 45, 60, 90):
            pref.menit_pengingat = 60
        js = request.POST.get("jenis_suara")
        if js in ("beep", "bell", "adzan"):
            pref.jenis_suara = js
        pref.save()
        messages.success(request, "Pengaturan notifikasi disimpan.")
        return redirect("notifications:settings")
    return render(request, "notifications/settings.html", {
        "pref": pref,
        "vapid_public_key": getattr(settings, "VAPID_PUBLIC_KEY", ""),
    })


@login_required
@require_POST
def mark_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    notification.is_read = True
    notification.save(update_fields=["is_read"])
    return redirect(notification.link or "notifications:center")


@login_required
@require_POST
def mark_all_read(request):
    request.user.notifikasi.filter(is_read=False).update(is_read=True)
    return redirect("notifications:center")


@login_required
@require_POST
def push_subscribe(request):
    import json

    data = json.loads(request.body.decode("utf-8"))
    PushSubscription.objects.update_or_create(
        user=request.user,
        endpoint=data["endpoint"],
        defaults={
            "p256dh": data["keys"]["p256dh"],
            "auth": data["keys"]["auth"],
            "user_agent": request.META.get("HTTP_USER_AGENT", ""),
        },
    )
    return JsonResponse({"status": "ok"})
