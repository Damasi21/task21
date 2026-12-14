from django.db import models
from django.core.exceptions import ValidationError

from apps.common.models import TenantModel


class Proposal(TenantModel):
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, blank=True, null=True, related_name='%(app_label)s_items', verbose_name='Projeto')

    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        SENT = "sent", "Enviada"
        ACCEPTED = "accepted", "Aceita"
        REJECTED = "rejected", "Recusada"
        EXPIRED = "expired", "Expirada"

    code = models.CharField(max_length=40)
    customer = models.ForeignKey("customers.Customer", on_delete=models.CASCADE, related_name="proposals")
    opportunity = models.ForeignKey("opportunities.Opportunity", on_delete=models.SET_NULL, blank=True, null=True, related_name="proposals")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    title = models.CharField(max_length=180)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    valid_until = models.DateField(blank=True, null=True)
    pdf = models.FileField(upload_to="pdfs/proposals/", blank=True, null=True)
    notes = models.TextField(blank=True)

    payment_terms = models.CharField(max_length=180, blank=True)
    freight_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    freight_details = models.TextField(blank=True)
    additional_info = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["company", "code"], name="unique_company_proposal_code"),
            models.UniqueConstraint(fields=["opportunity"], condition=models.Q(opportunity__isnull=False), name="one_proposal_per_negotiation"),
        ]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "customer"]),
        ]
        verbose_name = "proposta"
        verbose_name_plural = "propostas"

    def __str__(self):
        return f"{self.code} - {self.title}"

    def clean(self):
        super().clean()
        if self.project_id and self.project.company_id != self.company_id:
            raise ValidationError({'project':'O projeto deve pertencer à mesma empresa.'})
        if self.project_id and self.opportunity_id and self.project_id != self.opportunity.project_id:
            raise ValidationError({'project':'O projeto deve ser definido pela negociação vinculada.'})
        if self.opportunity_id and (self.opportunity.company_id != self.company_id or self.opportunity.customer_id != self.customer_id):
            raise ValidationError({"opportunity": "A negociação deve pertencer à mesma empresa e ao mesmo cliente da proposta."})


class ProposalItem(TenantModel):
    proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("products.Product", on_delete=models.SET_NULL, blank=True, null=True)
    service = models.ForeignKey("services.Service", on_delete=models.SET_NULL, blank=True, null=True)
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ["id"]
        verbose_name = "item da proposta"
        verbose_name_plural = "itens da proposta"

    def __str__(self):
        return self.description
