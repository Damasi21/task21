from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from apps.common.models import TenantModel


class Project(TenantModel):
    class Status(models.TextChoices):
        PLANNED = 'planned', 'Planejado'
        IN_PROGRESS = 'in_progress', 'Em andamento'
        COMPLETED = 'completed', 'Concluído'
        ON_HOLD = 'on_hold', 'Pausado'
        CANCELED = 'canceled', 'Cancelado'

    main_customer = models.ForeignKey('customers.Customer',on_delete=models.SET_NULL,blank=True,null=True,related_name='main_projects',verbose_name='Empresa principal')
    name = models.CharField('Nome do projeto', max_length=180)
    description = models.TextField('Observações', blank=True)
    start_date = models.DateField('Data de início', blank=True, null=True)
    end_date = models.DateField('Data de término', blank=True, null=True)
    status = models.CharField('Situação', max_length=20, choices=Status.choices, default=Status.PLANNED)
    responsible = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='projects_responsible', verbose_name='Responsável')
    customers = models.ManyToManyField('customers.Customer', through='ProjectParticipant', related_name='projects')

    class Meta:
        ordering = ['-created_at', '-pk']

    def clean(self):
        super().clean()
        if self.main_customer_id and self.main_customer.company_id != self.company_id:
            raise ValidationError({'main_customer':'A empresa principal deve pertencer à mesma empresa do projeto.'})
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({'end_date':'O término não pode ser anterior ao início.'})

    def __str__(self):
        return self.name


class ProjectParticipant(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='participants')
    customer = models.ForeignKey('customers.Customer', on_delete=models.CASCADE, related_name='project_participations', verbose_name='Cliente / empresa envolvida')
    role = models.CharField('Papel no projeto', max_length=120, blank=True)

    class Meta:
        ordering = ['pk']
        constraints = [models.UniqueConstraint(fields=['project','customer'], name='unique_project_customer')]

    def clean(self):
        super().clean()
        if self.project_id and self.customer_id and self.project.company_id != self.customer.company_id:
            raise ValidationError({'customer':'O cliente deve pertencer à mesma empresa do projeto.'})
