from django.contrib import admin

from .models import Company, CompanyMembership


class CompanyMembershipInline(admin.TabularInline):
    model = CompanyMembership
    extra = 0


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    inlines = [CompanyMembershipInline]
    list_display = ("name", "tax_id", "group", "email", "phone", "is_active")
    search_fields = ("name", "legal_name", "tax_id", "group", "email")
    list_filter = ("group", "is_active")


@admin.register(CompanyMembership)
class CompanyMembershipAdmin(admin.ModelAdmin):
    list_display = ("company", "user", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("company__name", "user__username", "user__email")
