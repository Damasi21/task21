from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.forms import BaseInlineFormSet, inlineformset_factory
from apps.customers.models import Customer
from apps.configurations.models import ProjectRole
from .models import Project, ProjectParticipant
from apps.tasks.models import Task


class ActivityInlineForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['assigned_to', 'priority', 'planned_start_date', 'due_at']
        widgets = {
            'planned_start_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'due_at': forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
        }

    def __init__(self, *args, company, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.auto_id = f'activity-{self.instance.pk}-%s'
        self.fields['assigned_to'].queryset = get_user_model().objects.filter(is_active=True).filter(
            Q(company_memberships__company=company, company_memberships__is_active=True) | Q(pk=user.pk)
        ).distinct()
        # Keep an existing assignment visible without allowing another company's user.
        if self.instance.assigned_to_id:
            self.fields['assigned_to'].queryset = get_user_model().objects.filter(
                Q(pk__in=self.fields['assigned_to'].queryset.values('pk')) | Q(pk=self.instance.assigned_to_id)
            )
        self.fields['assigned_to'].empty_label = 'Não informado'
        labels = {'assigned_to': 'Responsável', 'priority': 'Prioridade', 'planned_start_date': 'Início previsto', 'due_at': 'Prazo'}
        for name, field in self.fields.items():
            field.widget.attrs.update({'class': 'form-control', 'form': f'activity-{self.instance.pk}', 'aria-label': f'{labels[name]} — {self.instance.title}'})


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name','main_customer','start_date','end_date','responsible','status','description']
        widgets = {'main_customer':forms.HiddenInput(), 'start_date':forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}), 'end_date':forms.DateInput(format='%Y-%m-%d',attrs={'type':'date'}), 'description':forms.Textarea(attrs={'rows':4})}

    def __init__(self, *args, company, user, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and not self.instance.responsible_id:
            if not self.initial.get('responsible'):
                self.initial['responsible'] = user.pk
        self.fields['main_customer'].queryset = Customer.objects.filter(company=company).filter(Q(is_active=True)|Q(pk=self.instance.main_customer_id))
        self.fields['responsible'].queryset = get_user_model().objects.filter(is_active=True).filter(Q(company_memberships__company=company,company_memberships__is_active=True) | Q(pk=user.pk) | Q(pk=self.instance.responsible_id)).distinct()
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


    @property
    def main_customer_name(self):
        value=str(self['main_customer'].value() or '')
        customer=self.fields['main_customer'].queryset.filter(pk=value).first() if value.isdecimal() else None
        return (customer.suggested_name or customer.name) if customer else ''


class ProjectNotesForm(forms.ModelForm):
    class Meta:
        model=Project
        fields=['description']
        labels={'description':'Observações'}
        widgets={'description':forms.Textarea(attrs={'class':'form-control','rows':6})}


class ParticipantForm(forms.ModelForm):
    role = forms.ChoiceField(label='Papel no projeto', required=False)

    class Meta:
        model = ProjectParticipant
        fields = ['customer','role']
        widgets = {'customer':forms.HiddenInput()}

    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(role.name,role.name) for role in ProjectRole.objects.filter(company=company,is_active=True)]
        if self.instance.role and self.instance.role not in dict(choices):
            choices.append((self.instance.role,self.instance.role))
        self.fields['role'].choices = [('', 'Selecione o papel')] + choices
        self.fields['customer'].queryset = Customer.objects.filter(company=company).filter(Q(is_active=True) | Q(pk=self.instance.customer_id))
        self.fields['customer'].label_from_instance = lambda obj: obj.suggested_name or obj.name
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


    @property
    def selected_customer_name(self):
        value = str(self['customer'].value() or '')
        if not value.isdecimal():
            return ''
        customer = self.fields['customer'].queryset.filter(pk=value).first()
        return (customer.suggested_name or customer.name) if customer else ''


class ScopedParticipants(BaseInlineFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        form.fields['id'].queryset = ProjectParticipant.objects.filter(project_id=self.instance.pk) if self.instance.pk else ProjectParticipant.objects.none()

    def clean(self):
        super().clean()
        if self.is_bound and self.initial_form_count() != len(self.get_queryset()):
            raise forms.ValidationError('Os envolvidos mudaram. Reabra o projeto e tente novamente.')
        ids = set()
        for form in self.forms:
            item = getattr(form, 'cleaned_data', {}).get('id')
            if item and item.customer_id==self.instance.main_customer_id and form.cleaned_data.get('DELETE'):
                raise forms.ValidationError('A empresa principal deve permanecer entre os envolvidos.')
            if item and item.pk in ids:
                raise forms.ValidationError('Envolvido repetido no formulário.')
            if item:
                ids.add(item.pk)


ParticipantFormSet = inlineformset_factory(Project, ProjectParticipant, form=ParticipantForm, formset=ScopedParticipants, extra=1, can_delete=True, max_num=100, validate_max=True, absolute_max=100)
