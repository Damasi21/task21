from django.contrib import admin

from .models import Interaction


@admin.register(Interaction)
class InteractionAdmin(admin.ModelAdmin):
    list_display = ("subject", "company", "channel", "direction", "customer", "owner", "occurred_at", "is_active")
    list_filter = ("company", "channel", "direction", "owner", "is_active")
    search_fields = ("subject", "content", "customer__name", "contact__name", "opportunity__title")
