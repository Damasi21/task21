import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse

from apps.companies.models import Company
from apps.contacts.models import Contact
from apps.customers.models import Customer
from .models import IntegrationConnection, OmieImportJob, OmieCustomerLink
from .omie import advance_job, fetch_clients, OmieError


def row(code=100, tag="Cliente", **kwargs):
    return {"codigo_cliente_omie": code, "razao_social": "EMPRESA TESTE", "nome_fantasia": "LOJA TESTE",
        "cnpj_cpf": "12.345.678/0001-90", "email": "LOJA@EXEMPLO.COM", "telefone1_ddd": "11",
        "telefone1_numero": "999991234", "contato": "MARIA SILVA", "endereco": "RUA TESTE",
        "cidade": "SAO PAULO", "estado": "SP", "tags": [{"tag": tag}], **kwargs}


class OmieImportTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Importadora")
        self.other = Company.objects.create(name="Outra")
        self.connection = IntegrationConnection.objects.create(company=self.company, provider="omie", name="OMIE",
            credentials={"app_key": "KEY", "app_secret": "SECRET"}, status="disconnected")
        self.job = OmieImportJob.objects.create(connection=self.connection)
        self.user = get_user_model().objects.create_superuser(username="import-test", email="test@example.com", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()

    @patch("apps.integrations.omie.fetch_clients")
    def test_pagination_tag_filter_normalization_and_repeat(self, fetch):
        fetch.side_effect = [([row(tag=" cLiEnTe "), row(101, "Fornecedor"), row(102, "Clientes")], 2),
            ([row(103, cnpj_cpf="", contato="")], 2)]
        first = advance_job(self.job)
        self.assertEqual((first.page, first.state, first.created, first.skipped), (1, "pending", 1, 2))
        self.assertEqual(Customer.objects.count(), 1)
        customer = Customer.objects.get()
        self.assertEqual(customer.name, "Empresa Teste")
        self.assertEqual(customer.email, "loja@exemplo.com")
        self.assertEqual(customer.phone, "(11) 99999-1234")
        self.assertEqual(customer.tags.get().name, "Cliente")
        self.assertEqual(Contact.objects.get().name, "Maria Silva")
        finished = advance_job(first)
        self.assertEqual((finished.page, finished.state, finished.created, finished.skipped), (2, "complete", 2, 2))
        self.connection.refresh_from_db()
        self.assertIsNotNone(self.connection.last_sync_at)
        self.assertEqual(self.connection.status, "active")
        self.assertEqual(advance_job(finished).pk, finished.pk)
        self.assertEqual(fetch.call_count, 2)
        customer.suggested_name = "Nome Mantido"
        customer.status = "Preferencial"
        customer.save()
        new_job = OmieImportJob.objects.create(connection=self.connection)
        fetch.side_effect = None
        fetch.return_value = ([row(razao_social="NOVA RAZAO")], 1)
        repeat = advance_job(new_job)
        self.assertEqual((repeat.created, repeat.updated), (0, 1))
        self.assertEqual(Customer.objects.count(), 2)
        self.assertEqual(Contact.objects.count(), 1)
        customer.refresh_from_db()
        self.assertEqual(customer.name, "Nova Razao")
        self.assertEqual(customer.suggested_name, "Nome Mantido")
        self.assertEqual(customer.status, "Preferencial")

    @patch("apps.integrations.omie.fetch_clients")
    def test_city_removes_parentheses_on_creation_and_update(self, fetch):
        fetch.return_value = ([row(cidade="SOROCABA (SP)")], 1)
        advance_job(self.job)
        customer = Customer.objects.get(company=self.company)
        self.assertEqual(customer.city, "Sorocaba")
        self.assertEqual(customer.state, "SP")
        customer.city = "Sorocaba (Sp)"
        customer.latitude = "-23.501000"
        customer.longitude = "-47.458000"
        customer.save()
        repeat = OmieImportJob.objects.create(connection=self.connection)
        advance_job(repeat)
        customer.refresh_from_db()
        self.assertEqual(customer.city, "Sorocaba")
        self.assertIsNotNone(customer.latitude)
        self.assertIsNotNone(customer.longitude)
        self.assertEqual(Customer.objects.filter(company=self.company).count(), 1)

    @patch("apps.integrations.omie.fetch_clients")
    def test_existing_document_is_matched_only_in_selected_company(self, fetch):
        own = Customer.objects.create(company=self.company, name="Existente", tax_id="12345678000190")
        other = Customer.objects.create(company=self.other, name="Outra", tax_id="12345678000190")
        fetch.return_value = ([row()], 1)
        result = advance_job(self.job)
        self.assertEqual((result.created, result.updated), (0, 1))
        self.assertEqual(OmieCustomerLink.objects.get().customer_id, own.pk)
        other.refresh_from_db()
        self.assertEqual(other.name, "Outra")

    @patch("apps.integrations.omie.fetch_clients")
    def test_failure_retains_previous_pages_and_rolls_back_current_page(self, fetch):
        fetch.side_effect = [([row()], 2), ([row(101, cnpj_cpf=""), row(102, razao_social="", nome_fantasia="")], 2)]
        first = advance_job(self.job)
        failed = advance_job(first)
        self.assertEqual((failed.state, failed.page, failed.created), ("error", 1, 1))
        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(OmieCustomerLink.objects.count(), 1)
        self.connection.refresh_from_db()
        self.assertIsNone(self.connection.last_sync_at)

    @patch("apps.integrations.omie.fetch_clients")
    def test_no_matching_tags_finishes_without_creating_customers(self, fetch):
        fetch.return_value = ([row(tag="Fornecedor"), row(101, tags=[])], 1)
        result = advance_job(self.job)
        self.assertEqual((result.state, result.created, result.skipped), ("complete", 0, 2))
        self.assertFalse(Customer.objects.exists())

    @patch("apps.integrations.omie.fetch_clients")
    def test_routes_resume_job_and_protect_tenant(self, fetch):
        start = reverse("configurations:omie_import_start")
        self.assertEqual(self.client.get(start).status_code, 405)
        self.assertEqual(self.client.post(start).json()["id"], self.job.pk)
        self.assertEqual(self.client.post(start).json()["id"], self.job.pk)
        fetch.return_value = ([row()], 1)
        step = reverse("configurations:omie_import_step", args=[self.job.pk])
        data = self.client.post(step).json()
        self.assertEqual((data["percent"], data["state"]), (100, "complete"))
        self.assertNotIn("credentials", data)
        other_connection = IntegrationConnection.objects.create(company=self.other, provider="omie", name="OMIE")
        other_job = OmieImportJob.objects.create(connection=other_connection)
        self.assertEqual(self.client.post(reverse("configurations:omie_import_step", args=[other_job.pk])).status_code, 404)
        self.assertEqual(fetch.call_count, 1)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        session = csrf_client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.assertEqual(csrf_client.post(start).status_code, 403)

    def test_credentials_only_save_preserves_settings(self):
        self.connection.settings = {"products": True}
        self.connection.save()
        self.client.post(reverse("configurations:omie"), {"action": "credentials", "app_key": "NewKEY"})
        self.connection.refresh_from_db()
        self.assertEqual(self.connection.settings, {"products": True})
        self.assertEqual(self.connection.credentials, {"app_key": "NewKEY", "app_secret": "SECRET"})

    @patch("apps.integrations.omie.urlopen")
    def test_api_request_and_sanitized_failures(self, open_url):
        open_url.return_value = BytesIO(json.dumps({"pagina": 1, "total_de_paginas": 1, "clientes_cadastro": [row()]}).encode())
        records, pages = fetch_clients(self.connection.credentials, 1)
        request = open_url.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["call"], "ListarClientes")
        self.assertEqual(body["param"][0]["pagina"], 1)
        self.assertEqual(body["app_secret"], "SECRET")
        self.assertEqual((len(records), pages), (1, 1))
        open_url.return_value = BytesIO(b'{"faultstring":"SECRET sensitive failure"}')
        with self.assertRaises(OmieError) as error:
            fetch_clients(self.connection.credentials, 1)
        self.assertNotIn("SECRET", str(error.exception))
        open_url.side_effect = HTTPError("url", 429, "rate limit", {}, None)
        with self.assertRaisesMessage(OmieError, "Limite de consultas"):
            fetch_clients(self.connection.credentials, 1)
