import os

from .base import *  # noqa

DEBUG = os.environ.get("DEBUG", "false").lower() == "true"
_orig_secret = os.environ.get("DJANGO_SECRET_KEY", "")
if not _orig_secret or _orig_secret == "dev-secret-change-me-in-production":
    raise RuntimeError(
        "DJANGO_SECRET_KEY wajib diisi dengan nilai acak yang kuat di produksi. "
        "Set variabel lingkungan DJANGO_SECRET_KEY."
    )
SECRET_KEY = _orig_secret
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]

_db_url = os.environ.get("DATABASE_URL", "")
if _db_url.startswith("postgres"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("POSTGRES_DB", "masjidku"),
            "USER": os.environ.get("POSTGRES_USER", "masjidku"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "db"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

REDIS_URL = os.environ.get("REDIS_URL", "")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,
            "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
        }
    }
    CELERY_TASK_ALWAYS_EAGER = False
else:
    CELERY_TASK_ALWAYS_EAGER = True

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SESSION_COOKIE_SECURE = os.environ.get("HTTPS", "true").lower() == "true"
CSRF_COOKIE_SECURE = os.environ.get("HTTPS", "true").lower() == "true"
CSRF_TRUSTED_ORIGINS = [f"https://{h}" for h in ALLOWED_HOSTS if h]
