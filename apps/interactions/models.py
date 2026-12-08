from django.conf import settings
from django.db import models

from apps.common.models import TenantModel


class Interaction(TenantModel):
    class Channel(models.TextChoices):
        CALL = "call", "Ligacao"
        EMAIL = "email", "E-mail"
        WHATSAPP = "whatsapp", "WhatsApp"
        MEETING = "meeting", "Reuniao"
        NOTE = "note", "Nota"
        SYSTEM = "system", "Sistema"

    class Direction(models.TextChoices):
        INBOUND = "inbound", "Entrada"
        OUTBOUND = "outbound", "Saida"
        INTERNAL = "internal", "Interna"

    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, blank=True, null=True, related_name="interactions")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, blank=True, null=True, related_name="interactions")
    opportunity = models.ForeignKey("opportunities.Opportunity", on_delete=models.SET_NULL, blank=True, null=True, related_name="interactions")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name="interactions")
    channel = models.CharField(max_length=30, choices=Channel.choices)
    direction = models.CharField(max_length=20, choices=Direction.choices, default=Direction.INTERNAL)
    subject = models.CharField(max_length=180, blank=True)
    content = models.TextField(blank=True)
    occurred_at = models.DateTimeField()
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-occurred_at"]
        indexes = [
            models.Index(fields=["company", "customer"]),
            models.Index(fields=["company", "channel"]),
            models.Index(fields=["company", "occurred_at"]),
        ]
        verbose_name = "interacao"
        verbose_name_plural = "interacoes"

    def __str__(self):
        return self.subject or self.get_channel_display()
