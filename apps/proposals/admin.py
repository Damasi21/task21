from django.contrib import admin

from .models import Proposal, ProposalItem


class ProposalItemInline(admin.TabularInline):
    model = ProposalItem
    extra = 0


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    inlines = [ProposalItemInline]
    list_display = ("code", "title", "company", "customer", "status", "total", "valid_until", "is_active")
    list_filter = ("company", "status", "is_active")
    search_fields = ("code", "title", "customer__name")


@admin.register(ProposalItem)
class ProposalItemAdmin(admin.ModelAdmin):
    list_display = ("proposal", "description", "quantity", "unit_price", "total")
    search_fields = ("proposal__code", "description")
