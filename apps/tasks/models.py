from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.common.models import TenantModel


class Task(TenantModel):
    project = models.ForeignKey('projects.Project', on_delete=models.SET_NULL, blank=True, null=True, related_name='%(app_label)s_items', verbose_name='Projeto')

    project_stage = models.ForeignKey('configurations.ProjectStage',on_delete=models.SET_NULL,blank=True,null=True,related_name='tasks',verbose_name='Etapa do projeto')
    planned_start_date = models.DateField('Início previsto',blank=True,null=True)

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
        if self.project_stage_id and self.project_stage.company_id != self.company_id:
            raise ValidationError({'project_stage':'A etapa deve pertencer à mesma empresa.'})
        if self.planned_start_date and self.due_at and self.planned_start_date > timezone.localdate(self.due_at):
            raise ValidationError({'planned_start_date':'O início previsto não pode ser posterior ao prazo.'})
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
    def timeline(self):
        from datetime import datetime, time, timedelta
        now=timezone.now()
        today=timezone.localdate(now)
        start=self.planned_start_date
        end=timezone.localdate(self.due_at) if self.due_at else None
        elapsed=None
        if start and end and end>=start:
            start_at=timezone.make_aware(datetime.combine(start,time.min))
            duration=max(1,(self.due_at-start_at).total_seconds())
            elapsed=max(0,min(100,round(100*(now-start_at).total_seconds()/duration)))
        if self.status==self.Status.DONE:
            color='neutral'
            label=('Concluída com atraso' if self.completed_at>self.due_at else 'Concluída no prazo') if self.completed_at and self.due_at else 'Concluída'
        elif self.status==self.Status.CANCELED:
            color,label='neutral','Cancelada'
        elif self.due_at and self.due_at<now:
            color,label='late','Prazo vencido'
        elif start and start>today:
            color,label='future','Início futuro'
        elif self.due_at and self.due_at<=now+timedelta(days=3):
            color,label='warning','Vence em até 3 dias'
        elif self.due_at:
            color,label='on-time','Dentro do prazo'
        elif start:
            color,label='neutral','Sem prazo definido'
        else:
            color,label='neutral','Sem período definido'
        return {'color':color,'label':label,'start':start,'end':end,'elapsed':elapsed,'has_period':bool(start and end and end>=start)}

    @property
    def display_status(self):
        return self.get_display_status()

    def __str__(self):
        return self.title
