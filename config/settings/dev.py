from .base import *  # noqa

DEBUG = True
ALLOWED_HOSTS = ["*", "testserver"]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
STATICFILES_STORAGE = "django.contrib.staticfiles.storage.StaticFilesStorage"
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend" if os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend") == "django.core.mail.backends.console.EmailBackend" else EMAIL_BACKEND
CELERY_TASK_ALWAYS_EAGER = True
