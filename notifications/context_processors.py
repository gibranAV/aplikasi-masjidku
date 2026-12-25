def notifications(request):
    if getattr(request, "user", None) and request.user.is_authenticated:
        unread = request.user.notifikasi.filter(is_read=False).count()
        return {"unread_notifications": unread}
    return {"unread_notifications": 0}
