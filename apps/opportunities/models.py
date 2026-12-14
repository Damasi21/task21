from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.common.models import TenantModel


class Opportunity(TenantModel):
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, blank=True, null=True, related_name='%(app_label)s_items', verbose_name='Projeto')

    class Temperature(models.TextChoices):
        COLD = "cold", "Frio"
        WARM = "warm", "Morno"
        HOT = "hot", "Quente"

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
    temperature = models.CharField("Temperatura", max_length=10, choices=Temperature.choices, blank=True, default="")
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

    def clean(self):
        super().clean()
        if self.project_id and self.project.company_id != self.company_id:
            raise ValidationError({'project':'O projeto deve pertencer à mesma empresa.'})

    def __str__(self):
        return f"{self.number} - {self.title}" if self.pk else self.title

    @property
    def days_since_creation(self):
        if not self.created_at:
            return 0
        return max(0, (timezone.localdate() - timezone.localdate(self.created_at)).days)

    @property
    def number(self):
        return f"{self.pk:06d}" if self.pk else "Gerado ao salvar"


class NegotiationCompetitor(TenantModel):
    opportunity = models.ForeignKey(Opportunity,on_delete=models.CASCADE,related_name='competitor_links')
    competitor = models.ForeignKey('configurations.Competitor',on_delete=models.PROTECT,related_name='negotiation_links')
    notes = models.TextField('Observações',blank=True)

    class Meta:
        ordering = ['competitor__name','pk']
        constraints = [models.UniqueConstraint(fields=['opportunity','competitor'],name='unique_negotiation_competitor')]

    def clean(self):
        super().clean()
        if self.opportunity_id and self.opportunity.company_id != self.company_id:
            raise ValidationError({'opportunity':'Negociação de outra empresa.'})
        if self.competitor_id and self.competitor.company_id != self.company_id:
            raise ValidationError({'competitor':'Concorrente de outra empresa.'})
