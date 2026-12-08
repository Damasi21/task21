from django.conf import settings
from django.db import models

from apps.common.models import ActiveModel, TimeStampedModel


class Company(TimeStampedModel, ActiveModel):
    name = models.CharField(max_length=180)
    legal_name = models.CharField(max_length=220, blank=True)
    tax_id = models.CharField(max_length=32, blank=True, db_index=True)
    group = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    logo = models.ImageField(upload_to="companies/logos/", blank=True, null=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "empresa"
        verbose_name_plural = "empresas"

    def __str__(self):
        return self.name


class CompanyMembership(TimeStampedModel, ActiveModel):
    class Role(models.TextChoices):
        OWNER = "owner", "Proprietario"
        ADMIN = "admin", "Administrador"
        MANAGER = "manager", "Gestor"
        SALES = "sales", "Comercial"
        VIEWER = "viewer", "Leitura"

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company_memberships")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.SALES)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "user"], name="unique_company_user_membership")
        ]
        indexes = [
            models.Index(fields=["company", "user"]),
            models.Index(fields=["user", "is_active"]),
        ]
        verbose_name = "vinculo empresa-usuario"
        verbose_name_plural = "vinculos empresa-usuario"

    def __str__(self):
        return f"{self.user} em {self.company}"
