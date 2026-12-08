from django.contrib import admin

from .models import WhatsAppAccount, WhatsAppMessage


@admin.register(WhatsAppAccount)
class WhatsAppAccountAdmin(admin.ModelAdmin):
    list_display = ("phone_number", "company", "provider", "external_id", "is_active")
    list_filter = ("company", "provider", "is_active")
    search_fields = ("phone_number", "external_id")


@admin.register(WhatsAppMessage)
class WhatsAppMessageAdmin(admin.ModelAdmin):
    list_display = ("company", "direction", "status", "customer", "contact", "message_type", "created_at")
    list_filter = ("company", "direction", "status", "message_type")
    search_fields = ("content", "external_id", "customer__name", "contact__name")
