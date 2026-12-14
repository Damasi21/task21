from django import forms
from apps.common.forms import RegistrationTextMixin
from .models import KanbanColumn


class KanbanColumnForm(RegistrationTextMixin, forms.ModelForm):
    score = forms.IntegerField(label="Pontuação", min_value=0, max_value=2147483647, initial=0,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 0, "step": 1}))

    class Meta:
        model = KanbanColumn
        fields = ["name", "score"]
        labels = {"name": "Nome da coluna"}
        widgets = {"name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Nome da etapa"})}

    def clean_name(self):
        from apps.common.forms import normalize_registration_text
        return normalize_registration_text(self.cleaned_data["name"])

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("name") and KanbanColumn.objects.filter(company=self.instance.company, is_active=True,
            name__iexact=cleaned["name"]).exclude(pk=self.instance.pk).exists():
            self.add_error("name", "Já existe uma coluna com este nome.")
        return cleaned


class OmieConfigurationForm(forms.Form):
    app_key = forms.CharField(label="App Key", required=False, max_length=500,
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))
    app_secret = forms.CharField(label="App Secret", required=False, max_length=500,
        widget=forms.PasswordInput(attrs={"class": "form-control", "autocomplete": "new-password"}))
    customers = forms.BooleanField(label="Clientes", required=False)
    products = forms.BooleanField(label="Produtos", required=False)
    services = forms.BooleanField(label="Serviços", required=False)

    def __init__(self, *args, credentials=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.saved_credentials = credentials or {}
        for name in ("app_key", "app_secret"):
            if self.saved_credentials.get(name):
                self.fields[name].help_text = "Chave configurada. Deixe em branco para manter."

    def clean(self):
        cleaned = super().clean()
        for name in ("app_key", "app_secret"):
            if not cleaned.get(name) and not self.saved_credentials.get(name):
                self.add_error(name, "Informe esta chave.")
        return cleaned


from apps.companies.models import Company


class CompanyLogoForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ['logo']
        labels = {'logo': 'Foto / logotipo da empresa'}
        widgets = {'logo': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'})}

    remove_logo = forms.BooleanField(required=False, label='Remover a imagem atual')

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('remove_logo') and self.files.get('logo'):
            self.add_error('logo', 'Escolha uma nova imagem ou remova a atual, uma opção por vez.')
        elif cleaned.get('remove_logo'):
            cleaned["logo"] = False
        return cleaned


class ProposalSequenceForm(forms.Form):
    next_number = forms.IntegerField(label='Próximo número de proposta', min_value=1, max_value=999999999999, widget=forms.NumberInput(attrs={'class':'form-control', 'min':1}))


class PaymentConditionForm(forms.Form):
    name = forms.CharField(label='Condição de pagamento', max_length=180, widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Ex.: À vista ou 30/60 dias'}))


class ProjectRoleForm(forms.Form):
    name = forms.CharField(label='Papel do envolvido',max_length=120,widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Ex.: Contratante, Executora, Especificadora'}))


class CompetitorForm(forms.Form):
    name = forms.CharField(label='Nome do concorrente',max_length=180,widget=forms.TextInput(attrs={'class':'form-control','placeholder':'Nome da empresa concorrente'}))


class ProjectStageForm(forms.Form):
    name=forms.CharField(label='Etapa',max_length=120,widget=forms.TextInput(attrs={'class':'form-control'}))
    position=forms.IntegerField(label='Ordem',min_value=0,max_value=2147483647,required=False,initial=0,widget=forms.NumberInput(attrs={'class':'form-control','min':0}))
