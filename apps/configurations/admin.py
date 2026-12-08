from django.contrib import admin

from .models import CustomerGroup, CustomerSegment, CustomerStatus, CustomerTag, Salesperson


@admin.register(CustomerGroup)
class CustomerGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name",)


@admin.register(CustomerStatus)
class CustomerStatusAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "color", "is_default", "is_active")
    list_filter = ("company", "is_default", "is_active")
    search_fields = ("name", "description")


@admin.register(CustomerSegment)
class CustomerSegmentAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "description")


@admin.register(CustomerTag)
class CustomerTagAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "color", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name",)


@admin.register(Salesperson)
class SalespersonAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "email", "phone", "user", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "email", "phone", "user__username")
