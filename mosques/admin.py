from django.contrib import admin

from .models import Announcement, DocumentArchive, Masjid, MasjidGallery, MasjidUnit, Membership


class GalleryInline(admin.TabularInline):
    model = MasjidGallery
    extra = 0


@admin.register(Masjid)
class MasjidAdmin(admin.ModelAdmin):
    list_display = ["nama", "slug", "kota", "provinsi", "status", "created_at"]
    list_filter = ["status", "provinsi"]
    search_fields = ["nama", "slug"]
    inlines = [GalleryInline]


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "masjid", "peran", "status"]
    list_filter = ["peran", "status", "masjid"]
    search_fields = ["user__nama", "user__email"]


admin.site.register([MasjidUnit, Announcement, DocumentArchive])
