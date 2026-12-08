from django.contrib import admin

from .models import DashboardPreference


@admin.register(DashboardPreference)
class DashboardPreferenceAdmin(admin.ModelAdmin):
    list_display = ("company", "user", "is_active", "updated_at")
    list_filter = ("company", "is_active")
    search_fields = ("user__username", "user__email", "company__name")
