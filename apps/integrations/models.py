from django.db import models

from apps.common.models import TenantModel


class IntegrationConnection(TenantModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Ativa"
        PAUSED = "paused", "Pausada"
        ERROR = "error", "Erro"
        DISCONNECTED = "disconnected", "Desconectada"

    provider = models.CharField(max_length=80)
    name = models.CharField(max_length=160)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.ACTIVE)
    credentials = models.JSONField(default=dict, blank=True)
    settings = models.JSONField(default=dict, blank=True)
    last_sync_at = models.DateTimeField(blank=True, null=True)
    last_error = models.TextField(blank=True)

    class Meta:
        ordering = ["provider", "name"]
        indexes = [
            models.Index(fields=["company", "provider"]),
            models.Index(fields=["company", "status"]),
        ]
        verbose_name = "conexao de integracao"
        verbose_name_plural = "conexoes de integracao"

    def __str__(self):
        return f"{self.provider} - {self.name}"


class OmieCustomerLink(models.Model):
    connection = models.ForeignKey(IntegrationConnection, on_delete=models.CASCADE)
    remote_id = models.CharField(max_length=40)
    customer = models.ForeignKey("customers.Customer", on_delete=models.CASCADE)
    contact = models.ForeignKey("contacts.Contact", on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["connection", "remote_id"], name="unique_omie_customer_link")]


class OmieImportJob(models.Model):
    connection = models.ForeignKey(IntegrationConnection, on_delete=models.CASCADE)
    entity = models.CharField(max_length=20, default="customers")
    state = models.CharField(max_length=20, default="pending")
    page = models.PositiveIntegerField(default=0)
    total_pages = models.PositiveIntegerField(default=0)
    scanned = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    skipped = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["connection"], condition=models.Q(state="pending"), name="one_pending_omie_import")]


class WebhookEvent(TenantModel):
    provider = models.CharField(max_length=80)
    event_type = models.CharField(max_length=120)
    external_id = models.CharField(max_length=160, blank=True, db_index=True)
    payload = models.JSONField(default=dict, blank=True)
    processed_at = models.DateTimeField(blank=True, null=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "provider", "event_type"]),
            models.Index(fields=["company", "processed_at"]),
        ]
        verbose_name = "evento de webhook"
        verbose_name_plural = "eventos de webhook"

    def __str__(self):
        return f"{self.provider} - {self.event_type}"


class OmieCatalogLink(models.Model):
    connection = models.ForeignKey(IntegrationConnection, on_delete=models.CASCADE)
    entity = models.CharField(max_length=20)
    remote_id = models.CharField(max_length=40)
    product = models.ForeignKey("products.Product", on_delete=models.CASCADE, null=True, blank=True)
    service = models.ForeignKey("services.Service", on_delete=models.CASCADE, null=True, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["connection", "entity", "remote_id"], name="unique_omie_catalog_link")]
