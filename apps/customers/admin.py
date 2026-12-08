from django.contrib import admin

from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "status", "segment", "salesperson", "email", "phone", "whatsapp", "is_active")
    list_filter = ("company", "status", "customer_type", "segment", "group", "salesperson", "is_active")
    filter_horizontal = ("tags",)
    search_fields = ("name", "trading_name", "tax_id", "email", "phone", "whatsapp", "lead_source", "segment")
