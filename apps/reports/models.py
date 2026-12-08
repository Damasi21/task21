from django.conf import settings
from django.db import models

from apps.common.models import TenantModel


class SavedReport(TenantModel):
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name="saved_reports")
    query_key = models.CharField(max_length=120)
    parameters = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "query_key"]),
            models.Index(fields=["company", "name"]),
        ]
        verbose_name = "relatorio salvo"
        verbose_name_plural = "relatorios salvos"

    def __str__(self):
        return self.name
