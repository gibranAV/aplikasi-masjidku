from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("app/", include("dashboard.urls")),
    path("platform/", include("platforms.urls")),
    path("portal/", include("portal.urls")),
    path("m/", include("mosques.public_urls")),
    path("keuangan/", include("finance.urls")),
    path("keuangan-wakaf/", include(("finance.urls", "finance"), namespace="finance_wakaf")),
    path("ibadah/", include("worship.urls")),
    path("astronomi/", include("astronomy.urls")),
    path("notifikasi/", include("notifications.urls")),
    path("masjid/", include("mosques.urls")),
    path("manifest.json", TemplateView.as_view(template_name="pwa/manifest.json", content_type="application/manifest+json"), name="manifest"),
    path("sw.js", TemplateView.as_view(template_name="pwa/sw.js", content_type="application/javascript"), name="sw"),
    path("offline/", TemplateView.as_view(template_name="pwa/offline.html"), name="offline"),
]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
