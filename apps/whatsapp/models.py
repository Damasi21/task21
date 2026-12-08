from django.db import models

from apps.common.models import TenantModel


class WhatsAppAccount(TenantModel):
    provider = models.CharField(max_length=80, blank=True)
    phone_number = models.CharField(max_length=30)
    external_id = models.CharField(max_length=120, blank=True)
    settings = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["phone_number"]
        indexes = [models.Index(fields=["company", "phone_number"])]
        verbose_name = "conta WhatsApp"
        verbose_name_plural = "contas WhatsApp"

    def __str__(self):
        return self.phone_number


class WhatsAppMessage(TenantModel):
    class Direction(models.TextChoices):
        INBOUND = "inbound", "Recebida"
        OUTBOUND = "outbound", "Enviada"

    class Status(models.TextChoices):
        QUEUED = "queued", "Na fila"
        SENT = "sent", "Enviada"
        DELIVERED = "delivered", "Entregue"
        READ = "read", "Lida"
        FAILED = "failed", "Falhou"
        RECEIVED = "received", "Recebida"

    account = models.ForeignKey(WhatsAppAccount, on_delete=models.SET_NULL, blank=True, null=True, related_name="messages")
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, blank=True, null=True, related_name="whatsapp_messages")
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, blank=True, null=True, related_name="whatsapp_messages")
    direction = models.CharField(max_length=20, choices=Direction.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    message_type = models.CharField(max_length=40, default="text")
    content = models.TextField(blank=True)
    media_file = models.FileField(upload_to="whatsapp/files/", blank=True, null=True)
    external_id = models.CharField(max_length=120, blank=True, db_index=True)
    sent_at = models.DateTimeField(blank=True, null=True)
    received_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "direction"]),
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "created_at"]),
        ]
        verbose_name = "mensagem WhatsApp"
        verbose_name_plural = "mensagens WhatsApp"

    def __str__(self):
        return f"{self.get_direction_display()} - {self.created_at:%d/%m/%Y %H:%M}"
