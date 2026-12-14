from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from apps.common.forms import RegistrationTextMixin, normalize_registration_text
from apps.customers.models import Customer
from apps.projects.models import Project
from apps.configurations.models import KanbanColumn
from apps.tasks.models import Task
from .models import Opportunity


class CustomerChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.suggested_name or obj.name


class NegotiationForm(RegistrationTextMixin, forms.ModelForm):
    customer = CustomerChoiceField(queryset=Customer.objects.none(), label="Cliente", widget=forms.HiddenInput())
    title = forms.CharField(label="Nome da negociação", max_length=180, required=False)
    amount = forms.DecimalField(label="Valor previsto", min_value=0, max_digits=12, decimal_places=2, initial=0)

    class Meta:
        model = Opportunity
        fields = ["title", "customer", "project", "temperature", "kanban_column", "amount", "expected_close_date", "description"]
        labels = {"title": "Nome da negociação", "kanban_column": "Etapa do Kan Ban", "expected_close_date": "Previsão de fechamento", "description": "Informações da negociação"}
        widgets = {"expected_close_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}), "description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].queryset = Project.objects.filter(company=company).filter(Q(is_active=True) | Q(pk=self.instance.project_id))
        self.fields['project'].empty_label = 'Sem projeto'
        if not self.is_bound and not self.instance.pk:
            self.fields['project'].initial = self.initial.get('project')
        self.fields["customer"].queryset = Customer.objects.filter(company=company, is_active=True)
        self.fields["kanban_column"].queryset = KanbanColumn.objects.filter(company=company, is_active=True)
        if self.instance.pk:
            self.fields["customer"].queryset = Customer.objects.filter(company=company, pk=self.instance.customer_id)
            self.fields["customer"].disabled = True
        else:
            self.fields["kanban_column"].initial = self.fields["kanban_column"].queryset.first()
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("title") or "").strip() and cleaned.get("customer"):
            customer = cleaned["customer"]
            cleaned["title"] = normalize_registration_text(customer.suggested_name or customer.name)
        return cleaned


from apps.tasks.forms import TaskForm


class NegotiationTaskForm(TaskForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # These associations come from the negotiation, never from posted IDs.
        self.fields["customer"].disabled = True
        self.fields["opportunity"].disabled = True


class CompetitorLinkForm(forms.Form):
    competitor = forms.ModelChoiceField(queryset=None,label='Concorrente',widget=forms.Select(attrs={'class':'form-control'}))
    notes = forms.CharField(label='Observações',required=False,max_length=5000,widget=forms.Textarea(attrs={'class':'form-control','rows':3}))

    def __init__(self,*args,company,**kwargs):
        from apps.configurations.models import Competitor
        super().__init__(*args,**kwargs)
        self.fields['competitor'].queryset=Competitor.objects.filter(company=company,is_active=True)
        self.fields['competitor'].empty_label='Selecione o concorrente'


class CompetitorNotesForm(forms.Form):
    notes = forms.CharField(label='Observações',required=False,max_length=5000,widget=forms.Textarea(attrs={'class':'form-control','rows':3}))
