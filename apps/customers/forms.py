from django import forms
from django.db.models import Q
from django.core.validators import MinValueValidator, MaxValueValidator
from apps.common.forms import RegistrationTextMixin

from apps.configurations.models import CustomerGroup, CustomerSegment, CustomerStatus, CustomerTag, Salesperson
from apps.contacts.models import Contact

from .models import Customer


class CustomerForm(RegistrationTextMixin, forms.ModelForm):
    class Meta:
        model = Customer
        fields = [
            "name",
            "trading_name",
            "suggested_name",
            "tax_id",
            "customer_type",
            "phone",
            "whatsapp",
            "email",
            "website",
            "linkedin",
            "instagram",
            "postal_code",
            "address_line",
            "street_number",
            "complement",
            "neighborhood",
            "city",
            "state",
            "latitude",
            "longitude",
            "lead_source",
            "segment",
            "group",
            "salesperson",
            "tags",
            "status",
            "notes",
        ]
        labels = {
            "name": "Razao social / Nome",
            "trading_name": "Nome fantasia",
            "suggested_name": "Nome sugerido",
            "tax_id": "CNPJ/CPF",
            "customer_type": "Tipo de pessoa",
            "phone": "Telefone",
            "whatsapp": "WhatsApp",
            "email": "E-mail",
            "website": "Site",
            "postal_code": "CEP",
            "address_line": "Endereco",
            "street_number": "Numero",
            "complement": "Complemento",
            "neighborhood": "Bairro",
            "city": "Cidade",
            "state": "Estado",
            "latitude": "Latitude",
            "longitude": "Longitude",
            "lead_source": "Origem do lead",
            "segment": "Segmento",
            "group": "Grupo",
            "salesperson": "Vendedor responsavel",
            "tags": "Tags",
            "status": "Status",
            "notes": "Observacoes",
        }
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4}),
            "latitude": forms.NumberInput(attrs={"step": "0.000001"}),
            "longitude": forms.NumberInput(attrs={"step": "0.000001"}),
            "tags": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        company = kwargs.pop("company", None)
        super().__init__(*args, **kwargs)
        self.company = company or getattr(self.instance, "company", None)

        if self.company:
            self._configure_company_fields()

        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

        self.fields["tags"].widget.attrs.pop("class", None)
        self.fields["group"].empty_label = "Sem grupo"
        self.fields["group"].help_text = "Vincule clientes da mesma holding, matriz ou filiais."
        if not self.company:
            self.fields["group"].queryset = CustomerGroup.objects.none()
        self.fields["tax_id"].widget.attrs.update(
            {
                "data-tax-id": "true",
                "autocomplete": "off",
                "placeholder": "CPF ou CNPJ",
            }
        )
        self.fields["customer_type"].widget.attrs.update({"data-person-type": "true"})
        self.fields["name"].widget.attrs.update({"data-company-name": "true"})
        self.fields["trading_name"].widget.attrs.update({"data-trading-name": "true"})
        self.fields["phone"].widget.attrs.update({"data-phone": "true"})
        self.fields["whatsapp"].widget.attrs.update({"data-whatsapp": "true"})
        self.fields["email"].widget.attrs.update({"data-email": "true"})
        self.fields["postal_code"].widget.attrs.update({"data-postal-code": "true"})
        self.fields["address_line"].widget.attrs.update({"data-address-line": "true"})
        self.fields["street_number"].widget.attrs.update({"data-street-number": "true"})
        self.fields["complement"].widget.attrs.update({"data-complement": "true"})
        self.fields["neighborhood"].widget.attrs.update({"data-neighborhood": "true"})
        self.fields["city"].widget.attrs.update({"data-city": "true"})
        self.fields["state"].widget.attrs.update({"data-state": "true"})
        self.fields["segment"].widget.attrs.update({"data-segment": "true"})
        self.fields["status"].widget.attrs.update({"data-status": "true"})
        self.fields["latitude"].validators.extend([MinValueValidator(-90), MaxValueValidator(90)])
        self.fields["longitude"].validators.extend([MinValueValidator(-180), MaxValueValidator(180)])

    def clean(self):
        data = super().clean()
        if (data.get("latitude") is None) != (data.get("longitude") is None):
            self.add_error("latitude", "Informe latitude e longitude juntas ou deixe ambas vazias.")
        return data

    def _configure_company_fields(self):
        statuses = CustomerStatus.objects.filter(company=self.company, is_active=True)
        status_choices = [(status.name, status.name) for status in statuses]

        if not status_choices:
            status_choices = [("Lead", "Lead"), ("Ativo", "Ativo"), ("Inativo", "Inativo")]

        current_status = getattr(self.instance, "status", "")
        if current_status and current_status not in {value for value, _ in status_choices}:
            status_choices.insert(0, (current_status, current_status))

        self.fields["status"] = forms.ChoiceField(
            choices=status_choices,
            label=self.fields["status"].label,
            required=True,
        )

        segments = CustomerSegment.objects.filter(company=self.company, is_active=True)
        segment_choices = [("", "---------")] + [(segment.name, segment.name) for segment in segments]
        current_segment = getattr(self.instance, "segment", "")

        if current_segment and current_segment not in {value for value, _ in segment_choices}:
            segment_choices.insert(1, (current_segment, current_segment))

        self.fields["segment"] = forms.ChoiceField(
            choices=segment_choices,
            label=self.fields["segment"].label,
            required=False,
        )

        self.fields["salesperson"].queryset = Salesperson.objects.filter(company=self.company, is_active=True)
        self.fields["tags"].queryset = CustomerTag.objects.filter(company=self.company, is_active=True)
        self.fields["group"].queryset = CustomerGroup.objects.filter(company=self.company).filter(
            Q(is_active=True) | Q(pk=self.instance.group_id)
        )

    def save(self, commit=True):
        customer = super().save(commit=False)

        if customer.salesperson and customer.salesperson.user_id:
            customer.owner = customer.salesperson.user

        if commit:
            customer.save()
            self.save_m2m()

        return customer


class ContactForm(RegistrationTextMixin, forms.ModelForm):
    class Meta:
        model = Contact
        fields = ["name", "role", "email", "phone", "whatsapp", "is_primary", "notes"]
        labels = {
            "name": "Nome",
            "role": "Cargo",
            "email": "E-mail",
            "phone": "Telefone",
            "whatsapp": "WhatsApp",
            "is_primary": "Principal",
            "notes": "Observacoes",
        }
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "is_primary":
                field.widget.attrs.setdefault("class", "form-check-input")
            else:
                field.widget.attrs.setdefault("class", "form-control")
