from django.db import models

from apps.common.models import TenantModel


class Service(TenantModel):
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    estimated_hours = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["company", "name"])]
        verbose_name = "servico"
        verbose_name_plural = "servicos"

    def __str__(self):
        return self.name
