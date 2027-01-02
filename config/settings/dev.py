from .base import *  # noqa

DEBUG = True
ALLOWED_HOSTS = ["*", "testserver"]
# Percayai header dari reverse proxy (ngrok/cloudflare) agar Django tahu request HTTPS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
# Izinkan origin HTTPS dari tunnel (ngrok/cloudflare) agar POST & CSRF berfungsi.
_csrf_extra = os.environ.get("CSRF_TRUSTED_ORIGINS", "")
CSRF_TRUSTED_ORIGINS = [o.strip() for o in _csrf_extra.split(",") if o.strip()] + [
    "https://*.ngrok-free.app", "https://*.ngrok-free.dev", "https://*.ngrok.io",
    "https://*.trycloudflare.com",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
STORAGES = {**STORAGES, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend" if os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend") == "django.core.mail.backends.console.EmailBackend" else EMAIL_BACKEND
CELERY_TASK_ALWAYS_EAGER = True
