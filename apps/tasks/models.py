from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.common.models import TenantModel


class Task(TenantModel):
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, blank=True, null=True, related_name='%(app_label)s_items', verbose_name='Projeto')

    class Status(models.TextChoices):
        TODO = "todo", "Em aberto"
        IN_PROGRESS = "in_progress", "Em andamento"
        DONE = "done", "Concluída"
        PENDING = "pending", "Pendente"
        CANCELED = "canceled", "Cancelada"

    class Priority(models.TextChoices):
        LOW = "low", "Baixa"
        MEDIUM = "medium", "Média"
        HIGH = "high", "Alta"
        URGENT = "urgent", "Urgente"

    class Outcome(models.TextChoices):
        EFFECTIVE = "effective", "Efetiva"
        INEFFECTIVE = "ineffective", "Não efetiva"
        NO_RESPONSE = "no_response", "Sem resposta"
        BUSY = "busy", "Ocupado"

    class TaskType(models.TextChoices):
        CALL = "call", "Ligação"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "E-mail"
        IN_PERSON = "in_person", "Presencial"
        MEETING = "meeting", "Reunião"

    task_type = models.CharField("Tipo de tarefa", max_length=20, choices=TaskType.choices, blank=True, default="")
    outcome = models.CharField("Resultado", max_length=20, choices=Outcome.choices, blank=True, default="")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    customer = models.ForeignKey("customers.Customer", on_delete=models.SET_NULL, blank=True, null=True, related_name="tasks")
    opportunity = models.ForeignKey("opportunities.Opportunity", on_delete=models.SET_NULL, blank=True, null=True, related_name="tasks")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name="assigned_tasks")
    due_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.TODO)
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.MEDIUM)

    class Meta:
        ordering = ["status", "due_at", "-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "assigned_to"]),
            models.Index(fields=["company", "due_at"]),
        ]
        verbose_name = "tarefa"
        verbose_name_plural = "tarefas"

    def clean(self):
        super().clean()
        if self.project_id and self.project.company_id != self.company_id:
            raise ValidationError({'project':'O projeto deve pertencer à mesma empresa.'})
        if self.project_id and self.opportunity_id and self.project_id != self.opportunity.project_id:
            raise ValidationError({'project':'O projeto deve ser o mesmo da negociação.'})

    def get_display_status(self, now=None):
        # Completion/cancellation take precedence over the scheduled date.
        if self.status == self.Status.DONE:
            return {"color": "done", "label": self.get_status_display()}
        if self.status == self.Status.CANCELED:
            return {"color": "canceled", "label": self.get_status_display()}
        now = now or timezone.now()
        if self.due_at:
            if self.due_at < now:
                return {"color": "overdue", "label": "Atrasada"}
            if timezone.localdate(self.due_at) > timezone.localdate(now):
                return {"color": "future", "label": "Futura"}
        return {"color": "open", "label": self.get_status_display()}

    @property
    def display_status(self):
        return self.get_display_status()

    def __str__(self):
        return self.title
