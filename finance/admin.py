from django.contrib import admin

from .models import AuditLog, FundCategory, Transaction


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["waktu", "user", "aksi", "objek", "masjid", "ip"]
    list_filter = ["aksi", "masjid"]
    search_fields = ["aksi", "objek", "ringkasan"]
    readonly_fields = [f.name for f in AuditLog._meta.fields]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["tanggal", "masjid", "jenis", "kategori", "nominal", "metode", "is_void"]
    list_filter = ["jenis", "metode", "is_void", "masjid"]
    search_fields = ["keterangan", "referensi"]
    readonly_fields = ["voided_by", "voided_at"]


@admin.register(FundCategory)
class FundCategoryAdmin(admin.ModelAdmin):
    list_display = ["nama", "masjid", "jenis", "is_active"]
    list_filter = ["jenis", "is_active"]
