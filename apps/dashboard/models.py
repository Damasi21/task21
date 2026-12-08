from django.conf import settings
from django.db import models

from apps.common.models import TenantModel


class DashboardPreference(TenantModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dashboard_preferences")
    layout = models.JSONField(default=dict, blank=True)
    filters = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "user"], name="unique_company_user_dashboard_preference")
        ]
        verbose_name = "preferencia do dashboard"
        verbose_name_plural = "preferencias do dashboard"

    def __str__(self):
        return f"Dashboard de {self.user}"
