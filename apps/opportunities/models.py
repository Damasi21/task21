from django.conf import settings
from django.db import models

from apps.common.models import TenantModel


class Opportunity(TenantModel):
    class Stage(models.TextChoices):
        NEW = "new", "Novo"
        QUALIFICATION = "qualification", "Qualificacao"
        PROPOSAL = "proposal", "Proposta"
        NEGOTIATION = "negotiation", "Negociacao"
        WON = "won", "Ganho"
        LOST = "lost", "Perdido"

    customer = models.ForeignKey("customers.Customer", on_delete=models.CASCADE, related_name="opportunities")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, blank=True, null=True, related_name="opportunities")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name="opportunities")
    title = models.CharField(max_length=180)
    stage = models.CharField(max_length=30, choices=Stage.choices, default=Stage.NEW)
    kanban_column = models.ForeignKey("configurations.KanbanColumn", on_delete=models.SET_NULL,
        blank=True, null=True, related_name="opportunities")
    source = models.CharField(max_length=120, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    probability = models.PositiveSmallIntegerField(default=0)
    expected_close_date = models.DateField(blank=True, null=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["company", "stage"]),
            models.Index(fields=["company", "owner"]),
            models.Index(fields=["company", "expected_close_date"]),
        ]
        verbose_name = "oportunidade"
        verbose_name_plural = "oportunidades"

    def __str__(self):
        return f"{self.number} - {self.title}" if self.pk else self.title

    @property
    def number(self):
        return f"{self.pk:06d}" if self.pk else "Gerado ao salvar"
