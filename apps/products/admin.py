from django.contrib import admin

from .models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "sku", "category", "unit_price", "is_active")
    list_filter = ("company", "category", "is_active")
    search_fields = ("name", "sku", "category")
