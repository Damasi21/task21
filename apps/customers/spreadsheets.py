import re
import unicodedata
from io import BytesIO
from zipfile import BadZipFile

from django.db import transaction
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.configurations.models import CustomerGroup, CustomerTag, Salesperson
from .forms import ContactForm, CustomerForm
from .models import Customer


def key(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(value).lower()).encode("ascii", "ignore").decode())


CUSTOMER_COLUMNS = [
    ("suggested_name", "Nome sugerido"), ("name", "Razão social / Nome"), ("trading_name", "Nome fantasia"),
    ("customer_type", "Tipo de pessoa"), ("tax_id", "CNPJ/CPF"), ("phone", "Telefone"), ("whatsapp", "WhatsApp"),
    ("email", "E-mail"), ("website", "Site"), ("linkedin", "LinkedIn"), ("instagram", "Instagram"), ("lead_source", "Origem do lead"), ("segment", "Segmento"),
    ("salesperson", "Vendedor responsável"), ("status", "Status"), ("group", "Grupo"), ("tags", "Tags"),
    ("postal_code", "CEP"), ("address_line", "Endereço"), ("street_number", "Número"), ("complement", "Complemento"),
    ("neighborhood", "Bairro"), ("city", "Cidade"), ("state", "Estado"), ("latitude", "Latitude"),
    ("longitude", "Longitude"), ("notes", "Observações"),
]
CONTACT_COLUMNS = [(name, "Contato - " + label) for name, label in (
    ("name", "Nome"), ("role", "Cargo"), ("email", "E-mail"), ("phone", "Telefone"),
    ("whatsapp", "WhatsApp"), ("is_primary", "Principal"), ("notes", "Observações"),
)]
HEADERS = [label for _, label in CUSTOMER_COLUMNS + CONTACT_COLUMNS]


class SpreadsheetImportError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors))


def text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def import_customers(upload, company):
    if upload.size > 5 * 1024 * 1024:
        raise SpreadsheetImportError(["A planilha deve ter no máximo 5 MB."])
    try:
        workbook = load_workbook(BytesIO(upload.read()), read_only=True, data_only=False)
    except (BadZipFile, InvalidFileException, ValueError, OSError) as exc:
        raise SpreadsheetImportError(["Selecione uma planilha Excel válida no formato .xlsx."]) from exc
    try:
        if "Clientes" not in workbook.sheetnames:
            raise SpreadsheetImportError(["A planilha precisa conter a aba Clientes. Baixe o modelo."])
        sheet = workbook["Clientes"]
        if (sheet.max_row or 0) > 1001 or (sheet.max_column or 0) > 100:
            raise SpreadsheetImportError(["Importe até 1.000 clientes por planilha."])
        rows = sheet.iter_rows(max_col=100)
        first = next(rows, ())
        headers = [key(cell.value or "") for cell in first]
        nonempty = [header for header in headers if header]
        if len(set(nonempty)) != len(nonempty):
            raise SpreadsheetImportError(["Há títulos de colunas repetidos."])
        if key("Razão social / Nome") not in headers:
            raise SpreadsheetImportError(["Falta a coluna Razão social / Nome."])
        known = {key(label) for label in HEADERS}
        if set(nonempty) - known:
            raise SpreadsheetImportError(["Há colunas desconhecidas. Use os títulos do modelo."])
        mappings = {name: {key(item.name): item for item in model.objects.filter(company=company, is_active=True)}
                    for name, model in (("group", CustomerGroup), ("salesperson", Salesperson), ("tags", CustomerTag))}
        seen = {re.sub(r"\D", "", value) for value in Customer.objects.filter(company=company).exclude(tax_id="").values_list("tax_id", flat=True)}
        pending, errors = [], []
        for row_number, row in enumerate(rows, start=2):
            if row_number > 1001:
                raise SpreadsheetImportError(["Importe até 1.000 clientes por planilha."])
            if not any(cell.value is not None and text(cell.value) for cell in row):
                continue
            if any(cell.data_type == "f" for cell in row):
                errors.append(f"Linha {row_number}: use valores, não fórmulas.")
                continue
            values = {header: text(cell.value) for header, cell in zip(headers, row) if header}
            data = {name: values.get(key(label), "") for name, label in CUSTOMER_COLUMNS}
            contact_data = {name: values.get(key(label), "") for name, label in CONTACT_COLUMNS}
            tax_id = re.sub(r"\D", "", data["tax_id"])
            if tax_id and tax_id in seen:
                errors.append(f"Linha {row_number}: CNPJ/CPF já cadastrado ou repetido na planilha.")
                continue
            person_type = key(data["customer_type"])
            data["customer_type"] = {"": "company", "company": "company", "pessoajuridica": "company", "pj": "company",
                                     "person": "person", "pessoafisica": "person", "pf": "person"}.get(person_type, data["customer_type"])
            data["status"] = data["status"] or "Lead"
            row_errors = []
            for name in ("group", "salesperson"):
                value = data[name]
                item = mappings[name].get(key(value)) if value else None
                if value and not item:
                    row_errors.append(f"{dict(CUSTOMER_COLUMNS)[name]} não cadastrado em Configurações: {value}")
                data[name] = item.pk if item else ""
            tag_names = [value.strip() for value in data["tags"].split(";") if value.strip()]
            data["tags"] = []
            for value in tag_names:
                item = mappings["tags"].get(key(value))
                if not item:
                    row_errors.append(f"Tag não cadastrada em Configurações: {value}")
                else:
                    data["tags"].append(item.pk)
            for coordinate in ("latitude", "longitude"):
                data[coordinate] = data[coordinate].replace(",", ".")
            customer_form = CustomerForm(data=data, company=company)
            for name in ("status", "segment"):
                choices = {key(label): value for value, label in customer_form.fields[name].choices if value}
                if key(data[name]) in choices:
                    data[name] = choices[key(data[name])]
            if not customer_form.is_valid():
                row_errors.extend(f"{customer_form.fields[name].label if name in customer_form.fields else 'Cliente'}: {', '.join(messages)}"
                                  for name, messages in customer_form.errors.items())
            contact_form = None
            if any(value for name, value in contact_data.items() if name != "is_primary"):
                primary = key(contact_data["is_primary"])
                if primary not in {"", "sim", "nao", "true", "false", "1", "0"}:
                    row_errors.append("Contato - Principal deve ser Sim ou Não.")
                contact_data["is_primary"] = primary not in {"nao", "false", "0"}
                contact_form = ContactForm(data=contact_data)
                if not contact_form.is_valid():
                    row_errors.extend(f"Contato - {contact_form.fields[name].label}: {', '.join(messages)}" for name, messages in contact_form.errors.items())
            if row_errors:
                errors.extend(f"Linha {row_number}: {error}" for error in row_errors)
            else:
                pending.append((customer_form, contact_form))
                if tax_id:
                    seen.add(tax_id)
            if len(errors) >= 30:
                break
        if errors:
            raise SpreadsheetImportError(errors)
        if not pending:
            raise SpreadsheetImportError(["A aba Clientes não contém clientes para importar."])
        with transaction.atomic():
            for customer_form, contact_form in pending:
                customer = customer_form.save(commit=False)
                customer.company = company
                customer.save()
                customer_form.save_m2m()
                if contact_form:
                    contact = contact_form.save(commit=False)
                    contact.company = company
                    contact.customer = customer
                    contact.save()
        return len(pending)
    finally:
        workbook.close()
