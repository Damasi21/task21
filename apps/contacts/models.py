from django.db import models

from apps.common.models import TenantModel


class Contact(TenantModel):
    customer = models.ForeignKey("customers.Customer", on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(max_length=160)
    role = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    whatsapp = models.CharField(max_length=30, blank=True)
    is_primary = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["company", "customer"]),
            models.Index(fields=["company", "name"]),
        ]
        verbose_name = "contato"
        verbose_name_plural = "contatos"

    def __str__(self):
        return self.name
