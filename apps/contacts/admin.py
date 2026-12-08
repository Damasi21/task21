from django.contrib import admin

from .models import Contact


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("name", "customer", "company", "role", "email", "whatsapp", "is_primary", "is_active")
    list_filter = ("company", "is_primary", "is_active")
    search_fields = ("name", "customer__name", "email", "phone", "whatsapp")
