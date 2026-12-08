from django.contrib import admin

from .models import Opportunity


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "customer", "stage", "owner", "amount", "expected_close_date", "is_active")
    list_filter = ("company", "stage", "owner", "is_active")
    search_fields = ("title", "customer__name", "contact__name", "source")
