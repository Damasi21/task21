from django.db import models

from apps.common.models import TenantModel


class Product(TenantModel):
    name = models.CharField(max_length=180)
    sku = models.CharField(max_length=80, blank=True)
    category = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    image = models.ImageField(upload_to="products/images/", blank=True, null=True)

    unit = models.CharField(max_length=20, blank=True)
    ncm = models.CharField(max_length=8, blank=True)
    sped_item = models.CharField(max_length=100, blank=True)
    merchandise_origin = models.CharField(max_length=120, blank=True)
    cest = models.CharField(max_length=7, blank=True)
    ean_gtin = models.CharField(max_length=14, blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "sku"]),
        ]
        verbose_name = "produto"
        verbose_name_plural = "produtos"

    def __str__(self):
        return self.name
