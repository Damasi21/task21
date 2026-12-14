from datetime import datetime
from django import forms
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db.models import Q
from apps.customers.models import Customer
from apps.projects.models import Project
from apps.configurations.models import ProjectStage
from apps.opportunities.models import Opportunity
from apps.common.forms import RegistrationTextMixin
from .models import Task


class NegotiationSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        instance = getattr(value, "instance", None)
        if instance is not None and instance.customer_id:
            option["attrs"]["data-customer-id"] = str(instance.customer_id)
            option["attrs"]["data-project-id"] = str(instance.project_id or "")
        return option


class TaskForm(RegistrationTextMixin, forms.ModelForm):
    task_date = forms.DateField(label="Data da tarefa", required=False, widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    task_time = forms.TimeField(label="Horário", required=False, widget=forms.TimeInput(format="%H:%M", attrs={"type": "time"}))
    urgent = forms.BooleanField(label="Urgente", required=False)
    creation_date = forms.DateTimeField(label="Data da criação da tarefa", disabled=True, required=False,
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}))

    class Meta:
        model = Task
        fields = ["project", "project_stage", "planned_start_date", "customer", "title", "assigned_to", "task_type", "outcome", "description", "opportunity", "status", "priority", "due_at", "completed_at"]
        labels = {"title": "Assunto", "customer": "Cliente", "opportunity": "Negociação", "assigned_to": "Responsável", "status": "Situação", "priority": "Prioridade", "due_at": "Prazo", "completed_at": "Data de conclusão da tarefa", "description": "Descrição da tarefa"}
        widgets = {"planned_start_date":forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"}), "opportunity": NegotiationSelect(attrs={"data-task-opportunity": "true"}), "task_type": forms.RadioSelect(), "outcome": forms.RadioSelect(),
            "due_at": forms.HiddenInput(),
            "completed_at": forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
            "description": forms.Textarea(attrs={"rows": 5, "placeholder": "O que foi tratado e quais os próximos passos"}),
            "title": forms.TextInput(attrs={"placeholder": "Ex.: Retorno sobre a proposta"})}

    def __init__(self, *args, company, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.was_done = self.instance.status == "done"
        self.fields['project_stage'].queryset = ProjectStage.objects.filter(company=company).filter(Q(is_active=True)|Q(pk=self.instance.project_stage_id))
        self.fields['project_stage'].empty_label = 'Sem etapa'
        self.fields['project'].queryset = Project.objects.filter(company=company).filter(Q(is_active=True)|Q(pk=self.instance.project_id))
        self.fields['project'].empty_label = 'Sem projeto'
        self.fields['project'].widget.attrs['data-task-project'] = 'true'
        self.fields["customer"].queryset = Customer.objects.filter(company=company, is_active=True)
        self.fields["customer"].label_from_instance = lambda obj: obj.suggested_name or obj.name
        self.fields["customer"].empty_label = "Selecione o cliente ou empresa"
        self.fields["opportunity"].queryset = Opportunity.objects.filter(company=company, is_active=True, customer__company=company)
        self.fields["opportunity"].empty_label = "Sem negociação (relacionamento)"
        self.fields["assigned_to"].queryset = get_user_model().objects.filter(is_active=True).filter(Q(company_memberships__company=company, company_memberships__is_active=True) | Q(pk=user.pk)).distinct()
        self.fields["assigned_to"].required = True
        self.fields["assigned_to"].empty_label = "Selecione"
        self.fields["status"].required = False
        self.fields["priority"].required = False
        self.fields["task_type"].choices = [("", "Não informado"), *Task.TaskType.choices]
        self.fields["outcome"].choices = [("", "Não informado"), ("effective", "Efetivo"), ("no_response", "Sem resposta"), ("busy", "Ocupado"), ("ineffective", "Não efetivo")]
        self.fields["creation_date"].initial = self.instance.created_at if self.instance.pk else timezone.now()
        self.initial["urgent"] = self.instance.priority == "urgent"
        if self.instance.due_at:
            local = timezone.localtime(self.instance.due_at)
            self.initial.update(task_date=local.date(), task_time=local.time().replace(second=0, microsecond=0))
        if not self.instance.pk:
            if not self.initial.get("assigned_to") and not self.instance.assigned_to_id:
                self.initial["assigned_to"] = user.pk
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        for name in ("urgent", "task_type", "outcome"):
            self.fields[name].widget.attrs.pop("class", None)
        self.fields["description"].widget.attrs.pop("data-registration-text", None)
        self.fields["description"].widget.attrs["autocapitalize"] = "none"

    def clean(self):
        data = super().clean()
        opportunity, customer = data.get("opportunity"), data.get("customer")
        if opportunity:
            project = data.get('project')
            if project and project.pk != opportunity.project_id:
                self.add_error('project','O projeto deve ser o mesmo da negociação. Para uma tarefa geral, remova a negociação.')
            else:
                data['project'] = None  # The negotiation remains the single source of the project.
            if customer and customer.pk != opportunity.customer_id:
                self.add_error("opportunity", "A negociação deve pertencer ao cliente selecionado.")
            else:
                data["customer"] = opportunity.customer
        effective_project=opportunity.project if opportunity else data.get('project')
        if data.get('project_stage') and not effective_project:
            self.add_error('project_stage','Vincule a atividade a um projeto para definir a etapa.')
        date, time = data.get("task_date"), data.get("task_time")
        if bool(date) != bool(time):
            self.add_error("task_date" if not date else "task_time", "Informe a data e o horário da tarefa juntos.")
        elif date and time:
            try:
                data["due_at"] = forms.DateTimeField().clean(datetime.combine(date, time))
            except forms.ValidationError as error:
                self.add_error("task_time", error)
        elif "task_date" in self.data or "task_time" in self.data:
            data["due_at"] = None
        action = self.data.get("action", "save")
        data["status"] = "done" if action == "complete" else (data.get("status") or self.instance.status or "todo")
        if data.get("urgent"):
            data["priority"] = "urgent"
        elif self.instance.priority == "urgent" and "urgent" not in self.data:
            data["priority"] = data.get("priority") if data.get("priority") != "urgent" else "medium"
            data["priority"] = data["priority"] or "medium"
        else:
            data["priority"] = data.get("priority") or self.instance.priority or "medium"
        if data["status"] == "done":
            data["completed_at"] = data.get("completed_at") or self.instance.completed_at or timezone.now()
        else:
            data["completed_at"] = None
            if self.was_done:
                data["outcome"] = ""
        return data
