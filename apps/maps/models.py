from django.db import models

from apps.common.models import TenantModel


class MapPlace(TenantModel):
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, blank=True, null=True, related_name="map_places")
    name = models.CharField(max_length=180)
    address = models.CharField(max_length=255, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "latitude", "longitude"]),
        ]
        verbose_name = "local no mapa"
        verbose_name_plural = "locais no mapa"

    def __str__(self):
        return self.name
