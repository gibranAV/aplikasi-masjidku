from django.conf import settings


def platform_context(request):
    from platforms.models import PlatformSetting

    try:
        setting = PlatformSetting.current()
    except Exception:
        setting = None
    return {
        "platform_setting": setting,
        "VAPID_PUBLIC_KEY": getattr(settings, "VAPID_PUBLIC_KEY", ""),
    }
