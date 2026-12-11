from django import forms
from .models import Product


class ProductImageInput(forms.ClearableFileInput):
    template_name = 'products/image_input.html'


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['image', 'sku', 'name', 'unit', 'unit_price', 'category', 'description', 'ncm', 'sped_item', 'merchandise_origin', 'cest', 'ean_gtin']
        labels = {'image': 'Foto do produto', 'sku': 'Código do produto', 'name': 'Descrição', 'unit': 'Unidade de medida', 'unit_price': 'Valor', 'category': 'Família de produto', 'description': 'Características do produto', 'ncm': 'NCM', 'sped_item': 'Item do SPED', 'merchandise_origin': 'Origem da mercadoria', 'cest': 'CEST', 'ean_gtin': 'EAN / GTIN'}
        widgets = {'image': ProductImageInput(), 'description': forms.Textarea(attrs={'rows': 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs['class'] = 'form-control'
            if name in Product.UPPERCASE_FIELDS:
                field.widget.attrs.update({'data-product-uppercase': 'true', 'autocapitalize': 'characters'})
            if name in ('sku', 'name', 'unit', 'unit_price'):
                field.required = True
        self.fields['unit_price'].widget.attrs['min'] = '0'

    def clean(self):
        cleaned = super().clean()
        for name in Product.UPPERCASE_FIELDS:
            if name in cleaned:
                cleaned[name] = cleaned[name].upper()
        return cleaned

    def clean_unit_price(self):
        value = self.cleaned_data['unit_price']
        if value < 0:
            raise forms.ValidationError('O valor não pode ser negativo.')
        return value
