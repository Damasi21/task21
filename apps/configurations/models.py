from django.conf import settings
from django.db import models

from apps.common.models import TenantModel


class KanbanColumn(TenantModel):
    name = models.CharField(max_length=120)
    score = models.PositiveIntegerField(default=0)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [models.UniqueConstraint(fields=["company", "name"], condition=models.Q(is_active=True), name="unique_active_kanban_column")]
        verbose_name = "coluna do Kan Ban"
        verbose_name_plural = "colunas do Kan Ban"

    def __str__(self):
        return self.name


class CustomerGroup(TenantModel):
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_company_customer_group")
        ]
        verbose_name = "grupo de clientes"
        verbose_name_plural = "grupos de clientes"

    def __str__(self):
        return self.name


class CustomerStatus(TenantModel):
    name = models.CharField(max_length=80)
    color = models.CharField(max_length=20, default="#D3AF37")
    description = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_company_customer_status")
        ]
        verbose_name = "status"
        verbose_name_plural = "status"

    def __str__(self):
        return self.name


class CustomerSegment(TenantModel):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_company_customer_segment")
        ]
        verbose_name = "segmento"
        verbose_name_plural = "segmentos"

    def __str__(self):
        return self.name


class CustomerTag(TenantModel):
    name = models.CharField(max_length=80)
    color = models.CharField(max_length=20, default="#D3AF37")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_company_customer_tag")
        ]
        verbose_name = "tag"
        verbose_name_plural = "tags"

    def __str__(self):
        return self.name


class Salesperson(TenantModel):
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="salesperson_profiles",
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="unique_company_salesperson")
        ]
        verbose_name = "vendedor"
        verbose_name_plural = "vendedores"

    def __str__(self):
        return self.name


class ProposalSettings(models.Model):
    company = models.OneToOneField('companies.Company', on_delete=models.CASCADE, related_name='proposal_settings')
    next_number = models.PositiveBigIntegerField(default=1)


class PaymentCondition(TenantModel):
    name = models.CharField(max_length=180)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.UniqueConstraint(fields=['company', 'name'], condition=models.Q(is_active=True), name='unique_active_payment_condition')]

    def __str__(self):
        return self.name


class ProjectRole(TenantModel):
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ['name','pk']
        constraints = [models.UniqueConstraint(fields=['company','name'],condition=models.Q(is_active=True),name='unique_active_project_role')]

    def __str__(self):
        return self.name


class Competitor(TenantModel):
    name = models.CharField('Nome do concorrente',max_length=180)

    class Meta:
        ordering = ['name','pk']
        constraints = [models.UniqueConstraint(fields=['company','name'],condition=models.Q(is_active=True),name='unique_active_competitor')]
        verbose_name = 'concorrente'
        verbose_name_plural = 'concorrentes'

    def __str__(self):
        return self.name


class ProjectStage(TenantModel):
    name = models.CharField('Etapa',max_length=120)
    position = models.PositiveIntegerField('Ordem',default=0)

    class Meta:
        ordering = ['position','name','pk']
        constraints = [models.UniqueConstraint(fields=['company','name'],condition=models.Q(is_active=True),name='unique_active_project_stage')]

    def __str__(self):
        return self.name
