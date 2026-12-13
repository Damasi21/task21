from django.db import models

from apps.common.models import TenantModel


class Service(TenantModel):
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    estimated_hours = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)

    code = models.CharField(max_length=80, blank=True)
    nbs_code = models.CharField(max_length=20, blank=True)
    taxation_type = models.CharField(max_length=120, blank=True)
    municipal_service_code = models.CharField(max_length=80, blank=True)
    iss_rate = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    UPPERCASE_FIELDS = ('name', 'code', 'category', 'description', 'nbs_code', 'taxation_type', 'municipal_service_code')

    def save(self, *args, **kwargs):
        fields = kwargs.get('update_fields')
        for name in self.UPPERCASE_FIELDS:
            if fields is None or name in fields:
                setattr(self, name, (getattr(self, name) or '').upper())
        return super().save(*args, **kwargs)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["company", "name"])]
        verbose_name = "servico"
        verbose_name_plural = "servicos"

    def __str__(self):
        return self.name
