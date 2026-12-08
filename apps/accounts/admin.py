from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Perfil comercial", {"fields": ("phone", "job_title", "avatar")}),
    )
    list_display = ("username", "email", "first_name", "last_name", "is_staff", "is_active")
