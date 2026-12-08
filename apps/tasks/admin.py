from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "status", "priority", "assigned_to", "due_at", "is_active")
    list_filter = ("company", "status", "priority", "assigned_to", "is_active")
    search_fields = ("title", "description", "customer__name", "opportunity__title")
