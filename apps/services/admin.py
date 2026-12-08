from django.contrib import admin

from .models import Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "category", "base_price", "estimated_hours", "is_active")
    list_filter = ("company", "category", "is_active")
    search_fields = ("name", "category")
