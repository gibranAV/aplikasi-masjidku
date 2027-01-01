import json

from django.conf import settings
from django.core.mail import send_mail

from .models import Notification, NotificationPreference, PushSubscription


def notify(user, masjid=None, judul="", isi="", tipe="info", link=""):
    Notification.objects.create(
        user=user,
        masjid=masjid,
        judul=judul,
        isi=isi,
        tipe=tipe,
        link=link,
    )


def notify_platform_admins(judul, isi, tipe="sistem", link=""):
    from accounts.models import User

    for user in User.objects.filter(is_platform_admin=True, is_active=True):
        Notification.objects.create(
            user=user,
            masjid=None,
            judul=judul,
            isi=isi,
            tipe=tipe,
            link=link,
        )


def send_push_all(user, judul, isi, url="/app/notifikasi/", suara=False, jenis_suara="beep"):
    """Kirim Web Push ke semua subscription milik user (jika VAPID dikonfigurasi).

    `suara=True` meminta service worker membunyikan nada (jenis_suara) saat notif diterima.
    Mengembalikan jumlah push terkirim.
    """
    if not getattr(settings, "VAPID_PRIVATE_KEY", ""):
        return 0
    try:
        from pywebpush import webpush, WebPushException  # noqa: F401
    except Exception:
        return 0

    payload = json.dumps({
        "title": judul,
        "body": isi,
        "url": url,
        "sound": bool(suara),
        "soundType": jenis_suara,
    })
    sent = 0
    for sub in PushSubscription.objects.filter(user=user):
        try:
            webpush(
                subscription_info=sub.as_dict(),
                data=payload,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_public_key=getattr(settings, "VAPID_PUBLIC_KEY", ""),
                vapid_claims={"sub": f"mailto:{getattr(settings, 'VAPID_ADMIN_EMAIL', 'admin@almasajid.my.id')}"},
            )
            sent += 1
        except Exception:
            pass
    return sent


def push_and_store(user, masjid=None, judul="", isi="", tipe="jadwal", link="",
                   suara=False, jenis_suara="beep"):
    """Simpan Notification ke inbox + kirim push. Menghormati preferensi suara."""
    pref = NotificationPreference.get_for(user)
    # Tentukan suara efektif dari preferensi (fallback ke argumen).
    active_suara = suara and getattr(pref, "suara_sholat", True)
    notify(user=user, masjid=masjid, judul=judul, isi=isi, tipe=tipe, link=link)
    return send_push_all(user, judul, isi, url=link or "/app/notifikasi/",
                         suara=active_suara, jenis_suara=pref.jenis_suara or jenis_suara)


def send_verification_email(user):
    """Tidak lagi dipakai: akun staf dibuat superadmin (password langsung ditetapkan)."""
    return None
