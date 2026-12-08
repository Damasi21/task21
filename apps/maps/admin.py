from django.contrib import admin

from .models import MapPlace


@admin.register(MapPlace)
class MapPlaceAdmin(admin.ModelAdmin):
    list_display = ("name", "company", "customer", "latitude", "longitude", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "address", "customer__name")
