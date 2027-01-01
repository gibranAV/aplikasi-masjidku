import os
from urllib.parse import unquote, urlparse

from .base import *  # noqa

# Pakai nama variabel berbeda dari .env dev (DEBUG) agar file .env lokal tidak
# pernah menyalakan mode debug di server produksi.
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
_orig_secret = os.environ.get("DJANGO_SECRET_KEY", "")
if not _orig_secret or _orig_secret == "dev-secret-change-me-in-production" or len(_orig_secret) < 50:
    raise RuntimeError(
        "DJANGO_SECRET_KEY wajib diisi dengan nilai acak yang kuat (minimal 50 karakter) di produksi. "
        "Set variabel lingkungan DJANGO_SECRET_KEY."
    )
SECRET_KEY = _orig_secret
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
if not ALLOWED_HOSTS:
    raise RuntimeError(
        "ALLOWED_HOSTS wajib diisi di produksi, mis. ALLOWED_HOSTS=almasajid.my.id,www.almasajid.my.id"
    )

_db_url = os.environ.get("DATABASE_URL", "").strip()
if _db_url.startswith(("postgres://", "postgresql://", "postgres")):
    _parsed = urlparse(_db_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(_parsed.path.lstrip("/")) or os.environ.get("POSTGRES_DB", "almasajid"),
            "USER": unquote(_parsed.username or "") or os.environ.get("POSTGRES_USER", "almasajid"),
            "PASSWORD": unquote(_parsed.password or "") or os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": _parsed.hostname or os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT": str(_parsed.port or os.environ.get("POSTGRES_PORT", "5432")),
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
    if os.environ.get("ALLOW_SQLITE_PROD", "false").lower() != "true":
        import warnings

        warnings.warn(
            "Produksi memakai SQLite. Untuk trafik nyata gunakan PostgreSQL via DATABASE_URL, "
            "atau set ALLOW_SQLITE_PROD=true bila memang disengaja.",
            RuntimeWarning,
            stacklevel=1,
        )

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
_https = os.environ.get("HTTPS", "true").lower() == "true"
SESSION_COOKIE_SECURE = _https
CSRF_COOKIE_SECURE = _https
CSRF_TRUSTED_ORIGINS = [f"{'https' if _https else 'http'}://{h}" for h in ALLOWED_HOSTS if h]

# --- Hardening tambahan ---
SECURE_SSL_REDIRECT = _https
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "31536000")) if _https else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = _https
SECURE_HSTS_PRELOAD = _https
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

# Batas unggahan agar unggahan besar tidak menghabiskan memori/disk.
DATA_UPLOAD_MAX_MEMORY_SIZE = int(os.environ.get("DATA_UPLOAD_MAX_MEMORY_SIZE", str(10 * 1024 * 1024)))
FILE_UPLOAD_MAX_MEMORY_SIZE = int(os.environ.get("FILE_UPLOAD_MAX_MEMORY_SIZE", str(5 * 1024 * 1024)))
DATA_UPLOAD_MAX_NUMBER_FIELDS = int(os.environ.get("DATA_UPLOAD_MAX_NUMBER_FIELDS", "2000"))

# Logging terstruktur ke stdout (cocok untuk Docker/systemd/journald).
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": os.environ.get("LOG_LEVEL", "INFO"),
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}
