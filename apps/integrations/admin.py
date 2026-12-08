from django.contrib import admin

from .models import IntegrationConnection, WebhookEvent


@admin.register(IntegrationConnection)
class IntegrationConnectionAdmin(admin.ModelAdmin):
    list_display = ("provider", "name", "company", "status", "last_sync_at", "is_active")
    list_filter = ("company", "provider", "status", "is_active")
    search_fields = ("provider", "name", "last_error")


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = ("provider", "event_type", "company", "external_id", "processed_at", "created_at")
    list_filter = ("company", "provider", "event_type", "processed_at")
    search_fields = ("provider", "event_type", "external_id", "error")
