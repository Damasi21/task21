import re

from django import forms


def normalize_registration_text(value):
    """Capitalize each word in human-readable registration text."""
    if not value:
        return value
    return re.sub(r"[^\W\d_]+", lambda match: match.group().capitalize(), value)


class RegistrationTextMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        excluded_fields = {"tax_id", "phone", "whatsapp", "postal_code", "state", "street_number"}
        for name, field in self.fields.items():
            if (
                isinstance(field, forms.CharField)
                and not isinstance(field, (forms.EmailField, forms.URLField))
                and isinstance(field.widget, (forms.TextInput, forms.Textarea))
                and name not in excluded_fields
            ):
                field.widget.attrs["data-registration-text"] = "true"
                field.widget.attrs["autocapitalize"] = "words"

    def clean(self):
        cleaned_data = super().clean()
        for name, field in self.fields.items():
            if isinstance(field, forms.EmailField) and cleaned_data.get(name):
                cleaned_data[name] = cleaned_data[name].lower()
            if field.widget.attrs.get("data-registration-text") and name in cleaned_data:
                cleaned_data[name] = normalize_registration_text(cleaned_data[name])
        return cleaned_data
