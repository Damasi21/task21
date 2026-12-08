from django.conf import settings
from django.db import models

from apps.common.models import TenantModel


class Customer(TenantModel):
    class CustomerType(models.TextChoices):
        COMPANY = "company", "Pessoa juridica"
        PERSON = "person", "Pessoa fisica"

    class Status(models.TextChoices):
        LEAD = "lead", "Lead"
        ACTIVE = "active", "Ativo"
        INACTIVE = "inactive", "Inativo"

    customer_type = models.CharField(max_length=20, choices=CustomerType.choices, default=CustomerType.COMPANY)
    name = models.CharField(max_length=180)
    trading_name = models.CharField(max_length=180, blank=True)
    suggested_name = models.CharField(max_length=180, blank=True)
    tax_id = models.CharField(max_length=32, blank=True, db_index=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    whatsapp = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=80, default="Lead")
    website = models.URLField(blank=True)
    linkedin = models.URLField("LinkedIn", blank=True)
    instagram = models.URLField("Instagram", blank=True)
    image = models.ImageField(upload_to="customers/images/", blank=True, null=True)
    address_line = models.CharField(max_length=255, blank=True)
    street_number = models.CharField(max_length=30, blank=True)
    complement = models.CharField(max_length=120, blank=True)
    neighborhood = models.CharField(max_length=120, blank=True)
    city = models.CharField(max_length=120, blank=True)
    state = models.CharField(max_length=80, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    lead_source = models.CharField(max_length=120, blank=True)
    segment = models.CharField(max_length=120, blank=True)
    group = models.ForeignKey(
        "configurations.CustomerGroup",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="customers",
    )
    salesperson = models.ForeignKey(
        "configurations.Salesperson",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="customers",
    )
    tags = models.ManyToManyField("configurations.CustomerTag", blank=True, related_name="customers")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="customers",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "name"]),
            models.Index(fields=["company", "owner"]),
            models.Index(fields=["company", "salesperson"]),
        ]
        verbose_name = "cliente"
        verbose_name_plural = "clientes"

    def __str__(self):
        return self.name
