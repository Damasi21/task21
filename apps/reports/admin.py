from django.contrib import admin

from .models import SavedReport


@admin.register(SavedReport)
class SavedReportAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "query_key", "created_by", "is_active")
    list_filter = ("company", "query_key", "is_active")
    search_fields = ("name", "description", "query_key")
