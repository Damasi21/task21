from django import forms
from .models import Service


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['code', 'name', 'base_price', 'category', 'description', 'nbs_code', 'taxation_type', 'municipal_service_code', 'iss_rate']
        labels = {'code': 'Código do serviço', 'name': 'Descrição', 'base_price': 'Valor', 'category': 'Família do serviço', 'description': 'Características do serviço', 'nbs_code': 'Código NBS', 'taxation_type': 'Tipo de tributação', 'municipal_service_code': 'Código do serviço no município', 'iss_rate': 'Alíquota de ISS (%)'}
        widgets = {'description': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name in Service.UPPERCASE_FIELDS:
                field.widget.attrs.update({'data-service-uppercase': 'true', 'autocapitalize': 'characters'})
            if name in ('code', 'name', 'base_price'):
                field.required = True
        self.fields['base_price'].widget.attrs['min'] = '0'
        self.fields['iss_rate'].widget.attrs.update({'min': '0', 'max': '100', 'step': '0.01'})

    def clean(self):
        cleaned = super().clean()
        for name in Service.UPPERCASE_FIELDS:
            if name in cleaned:
                cleaned[name] = cleaned[name].upper()
        return cleaned

    def clean_base_price(self):
        value = self.cleaned_data['base_price']
        if value < 0:
            raise forms.ValidationError('O valor não pode ser negativo.')
        return value

    def clean_iss_rate(self):
        value = self.cleaned_data['iss_rate']
        if value is not None and not 0 <= value <= 100:
            raise forms.ValidationError('Informe um percentual entre 0 e 100.')
        return value
