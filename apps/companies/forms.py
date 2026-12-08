from django import forms
from apps.common.forms import RegistrationTextMixin

from .models import Company


class CompanyForm(RegistrationTextMixin, forms.ModelForm):
    class Meta:
        model = Company
        fields = ["name", "tax_id", "group", "logo"]
        labels = {
            "name": "Nome da Empresa",
            "tax_id": "CNPJ",
            "group": "Grupo",
            "logo": "Foto",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")
        self.fields["tax_id"].widget.attrs.update({"placeholder": "00.000.000/0000-00"})
