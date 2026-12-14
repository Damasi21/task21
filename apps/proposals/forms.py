from decimal import Decimal
from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory, BaseInlineFormSet
from apps.customers.models import Customer
from apps.projects.models import Project
from apps.configurations.models import PaymentCondition
from apps.products.models import Product
from apps.services.models import Service
from .models import Proposal, ProposalItem


class ProposalForm(forms.ModelForm):
    payment_terms = forms.ChoiceField(label='Condição de pagamento', required=False)

    class Meta:
        model = Proposal
        fields = ['project', 'customer', 'payment_terms', 'freight_amount', 'freight_details', 'additional_info', 'notes', 'status', 'valid_until', 'discount']
        labels = {'customer': 'Cliente', 'payment_terms': 'Forma de pagamento', 'freight_amount': 'Valor do frete', 'freight_details': 'Informações do frete', 'additional_info': 'Informações adicionais', 'notes': 'Observações', 'status': 'Situação', 'valid_until': 'Validade da proposta', 'discount': 'Desconto geral (R$)'}
        widgets = {'customer': forms.HiddenInput(), 'valid_until': forms.DateInput(format='%Y-%m-%d', attrs={'type':'date'}), 'freight_details': forms.Textarea(attrs={'rows':3}), 'additional_info': forms.Textarea(attrs={'rows':5}), 'notes': forms.Textarea(attrs={'rows':5})}

    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        choices = [(item.name, item.name) for item in PaymentCondition.objects.filter(company=company, is_active=True)]
        if self.instance.payment_terms and self.instance.payment_terms not in dict(choices):
            choices.append((self.instance.payment_terms, self.instance.payment_terms))
        self.fields['payment_terms'].choices = [('', 'Selecione')] + choices
        self.fields['project'].queryset = Project.objects.filter(company=company).filter(Q(is_active=True)|Q(pk=self.instance.project_id)|Q(pk=self.instance.opportunity.project_id if self.instance.opportunity_id else None))
        self.fields['project'].empty_label = 'Sem projeto'
        if self.instance.opportunity_id:
            self.fields['project'].disabled = True
            self.initial['project'] = self.instance.opportunity.project_id
        self.fields['customer'].queryset = Customer.objects.filter(company=company).filter(Q(is_active=True) | Q(pk=self.instance.customer_id))
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
        for name in ['freight_amount', 'discount']:
            self.fields[name].widget.attrs['min'] = '0'

    def clean(self):
        cleaned = super().clean()
        if self.instance.opportunity_id:
            cleaned['project'] = None
        for name in ['freight_amount', 'discount']:
            if cleaned.get(name) is not None and cleaned[name] < 0:
                self.add_error(name, 'O valor não pode ser negativo.')
        return cleaned


class ProposalItemForm(forms.ModelForm):
    class Meta:
        model = ProposalItem
        fields = ['product', 'service', 'description', 'quantity', 'unit_price']
        labels = {'product':'Produto', 'service':'Serviço', 'description':'Descrição', 'quantity':'Quantidade', 'unit_price':'Valor unitário'}

    def __init__(self, *args, company, proposal, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind
        self.fields.pop('service' if kind == 'products' else 'product')
        name = 'product' if kind == 'products' else 'service'
        model = Product if kind == 'products' else Service
        selected = getattr(self.instance, name + '_id')
        self.fields[name].queryset = model.objects.filter(company=company).filter(Q(is_active=True) | Q(pk=selected))
        self.fields['description'].required = False
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'
        self.fields['quantity'].widget.attrs.update({'min':'0.01', 'step':'0.01'})
        self.fields['unit_price'].widget.attrs.update({'min':'0', 'step':'0.01'})

    def clean(self):
        cleaned = super().clean()
        catalog = cleaned.get('product' if self.kind == 'products' else 'service')
        if not cleaned.get('description'):
            if catalog:
                cleaned['description'] = catalog.name
            else:
                self.add_error('description', 'Selecione um item ou informe a descrição.')
        if cleaned.get('quantity') is not None and cleaned['quantity'] <= 0:
            self.add_error('quantity', 'A quantidade deve ser maior que zero.')
        if cleaned.get('unit_price') is not None and cleaned['unit_price'] < 0:
            self.add_error('unit_price', 'O valor não pode ser negativo.')
        return cleaned


class ScopedItemFormSet(BaseInlineFormSet):
    def __init__(self, *args, company, kind, **kwargs):
        self.company = company
        self.kind = kind
        super().__init__(*args, **kwargs)

    def add_fields(self, form, index):
        super().add_fields(form, index)
        form.fields['id'].queryset = ProposalItem.objects.filter(company=self.company, proposal_id=self.instance.pk) if self.instance.pk else ProposalItem.objects.none()

    def clean(self):
        super().clean()
        if self.is_bound and self.initial_form_count() != len(self.get_queryset()):
            raise forms.ValidationError('A lista de itens mudou. Reabra a proposta e tente novamente.')
        seen = set()
        for form in self.forms:
            if not hasattr(form, 'cleaned_data'):
                continue
            item = form.cleaned_data.get('id')
            if item:
                valid_kind = item.service_id is None if self.kind == 'products' else item.service_id is not None
                if not valid_kind or item.pk in seen:
                    raise forms.ValidationError('Item inválido para esta aba.')
                seen.add(item.pk)


ItemFormSet = inlineformset_factory(Proposal, ProposalItem, form=ProposalItemForm, formset=ScopedItemFormSet, extra=0, can_delete=True, max_num=200, validate_max=True, absolute_max=200)
