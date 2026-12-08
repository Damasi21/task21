from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from apps.companies.models import Company
from apps.configurations.models import CustomerGroup, CustomerTag
from apps.contacts.models import Contact
from .forms import CustomerForm, ContactForm
from .models import Customer
from .spreadsheets import CUSTOMER_COLUMNS, CONTACT_COLUMNS, HEADERS, SpreadsheetImportError, import_customers

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def upload_with_rows(rows):
    """Populate test input values in the authored template's XML."""
    output = BytesIO()
    path = Path(settings.BASE_DIR, "static/downloads/modelo_clientes.xlsx")
    with ZipFile(path) as original, ZipFile(output, "w", ZIP_DEFLATED) as fixture:
        for entry in original.infolist():
            content = original.read(entry.filename)
            if entry.filename == "xl/worksheets/sheet1.xml":
                root = ET.fromstring(content)
                body = root.find(NS + "sheetData")
                for row in list(body)[1:]:
                    body.remove(row)
                header = list(body)[0]
                for cell in list(header):
                    header.remove(cell)
                for column, label in enumerate(HEADERS, 1):
                    cell = ET.SubElement(header, NS + "c", {"r": f"{get_column_letter(column)}1", "t": "inlineStr"})
                    ET.SubElement(ET.SubElement(cell, NS + "is"), NS + "t").text = label
                for index, values in enumerate(rows, 2):
                    row = ET.SubElement(body, NS + "row", {"r": str(index)})
                    for column, label in enumerate(HEADERS, 1):
                        if label in values:
                            cell = ET.SubElement(row, NS + "c", {"r": f"{get_column_letter(column)}{index}", "t": "inlineStr"})
                            ET.SubElement(ET.SubElement(cell, NS + "is"), NS + "t").text = str(values[label])
                content = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            fixture.writestr(entry, content)
    return SimpleUploadedFile("clientes.xlsx", output.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


class SpreadsheetImportTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="CRM Planilha")

    def test_template_includes_all_customer_fields_and_one_contact(self):
        self.assertEqual({name for name, _ in CUSTOMER_COLUMNS}, set(CustomerForm.Meta.fields))
        self.assertEqual({name for name, _ in CONTACT_COLUMNS}, set(ContactForm.base_fields))
        from apps.customers.views import spreadsheet_template
        from django.test import RequestFactory
        from unittest.mock import patch
        request = RequestFactory().get("/")
        request.user = type("User", (), {"is_authenticated": True})()
        request.session = {}
        with patch("apps.companies.utils.get_selected_company", return_value=self.company):
            response = spreadsheet_template(request)
        wb = load_workbook(BytesIO(b"".join(response.streaming_content)), read_only=True)
        try:
            self.assertEqual(list(next(wb["Clientes"].values)), HEADERS)
        finally:
            wb.close()

    def test_import_creates_client_and_only_one_contact_with_normalization(self):
        group = CustomerGroup.objects.create(company=self.company, name="Grupo Exemplo")
        tag = CustomerTag.objects.create(company=self.company, name="Quente")
        upload = upload_with_rows([{"Razão social / Nome": "EMPRESA EXEMPLO", "Nome sugerido": "LOJA EXEMPLO",
            "CNPJ/CPF": "01.234.567/0001-99", "CEP": "01234567", "Grupo": "Grupo Exemplo", "Tags": "Quente", "Tipo de pessoa": "Pessoa jurídica",
            "E-mail": "EMPRESA@EXEMPLO.COM", "Contato - Nome": "MARIA SILVA", "Contato - E-mail": "MARIA@EXEMPLO.COM"}])
        self.assertEqual(import_customers(upload, self.company), 1)
        customer = Customer.objects.get(company=self.company)
        self.assertEqual(customer.suggested_name, "Loja Exemplo")
        self.assertEqual(customer.email, "empresa@exemplo.com")
        self.assertEqual(customer.postal_code, "01234567")
        self.assertEqual(customer.group, group)
        self.assertEqual(list(customer.tags.all()), [tag])
        self.assertEqual(customer.contacts.count(), 1)
        contact = customer.contacts.get()
        self.assertTrue(contact.is_primary)
        self.assertEqual(contact.name, "Maria Silva")
        self.assertEqual(contact.email, "maria@exemplo.com")

    def test_invalid_row_prevents_partial_import(self):
        upload = upload_with_rows([{"Razão social / Nome": "Empresa Valida"}, {"Razão social / Nome": "", "Nome sugerido": "Invalida"}])
        with self.assertRaises(SpreadsheetImportError) as context:
            import_customers(upload, self.company)
        self.assertIn("Linha 3", str(context.exception))
        self.assertFalse(Customer.objects.exists())

    def test_duplicate_document_and_other_company_group_are_rejected(self):
        Customer.objects.create(company=self.company, name="Existente", tax_id="01.234.567/0001-99")
        with self.assertRaises(SpreadsheetImportError):
            import_customers(upload_with_rows([{"Razão social / Nome": "Duplicado", "CNPJ/CPF": "01234567000199"}]), self.company)
        other = Company.objects.create(name="Outra Empresa")
        CustomerGroup.objects.create(company=other, name="Grupo Privado")
        with self.assertRaises(SpreadsheetImportError):
            import_customers(upload_with_rows([{"Razão social / Nome": "Novo", "Grupo": "Grupo Privado"}]), self.company)
        self.assertEqual(Customer.objects.count(), 1)

    def test_download_and_import_routes_are_connected(self):
        user = get_user_model().objects.create_user(username="import_test", is_superuser=True)
        self.client.force_login(user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.assertContains(self.client.get(reverse("customers:list")), reverse("customers:spreadsheet_import"))
        response = self.client.get(reverse("customers:spreadsheet_template"))
        self.assertEqual(response.status_code, 200)
        # Close the download stream without emitting request_finished inside the
        # TestCase transaction (PostgreSQL closes that transaction connection).
        response.file_to_stream.close()
        response = self.client.post(reverse("customers:spreadsheet_import"), {"spreadsheet": upload_with_rows([{"Razão social / Nome": "Importado"}])})
        self.assertRedirects(response, reverse("customers:list"))
        self.assertEqual(Customer.objects.filter(company=self.company).count(), 1)
