from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from unittest.mock import patch
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.tasks.models import Task
from apps.products.models import Product
from apps.services.models import Service
from apps.integrations.models import IntegrationConnection, OmieImportJob
from apps.integrations.omie import advance_job, import_client

class WorkspaceTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Minha empresa")
        self.other = Company.objects.create(name="Outra")
        self.user = get_user_model().objects.create_superuser(username="workspace", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.customer = Customer.objects.create(company=self.company, name="Cliente", linkedin="https://linkedin.com/company/test", instagram="https://instagram.com/test", notes="Observação local")
        self.connection = IntegrationConnection.objects.create(company=self.company, provider="omie", name="Omie")

    def test_pages_and_company_isolation(self):
        Product.objects.create(company=self.other, name="Produto privado")
        Service.objects.create(company=self.other, name="Serviço privado")
        Task.objects.create(company=self.other, title="Tarefa privada")
        for name in ("products:list", "services:list", "tasks:list"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "privad")
        response = self.client.get(reverse("customers:detail", args=[self.customer.pk]))
        self.assertContains(response, self.customer.linkedin)
        foreign = Customer.objects.create(company=self.other, name="Privado")
        self.assertEqual(self.client.get(reverse("customers:detail", args=[foreign.pk])).status_code, 404)
        for name in ("products:create", "services:create", "tasks:create", "customers:create"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_task_rejects_foreign_customer_and_tracks_completion(self):
        foreign = Customer.objects.create(company=self.other, name="Privado")
        data = {"title": "Retornar", "customer": foreign.pk, "assigned_to": self.user.pk, "status": "done", "priority": "high"}
        response = self.client.post(reverse("tasks:create"), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.exists())
        data["customer"] = self.customer.pk
        self.assertEqual(self.client.post(reverse("tasks:create"), data).status_code, 302)
        task = Task.objects.get()
        self.assertIsNotNone(task.completed_at)
        data["status"] = "todo"
        self.client.post(reverse("tasks:update", args=[task.pk]), data)
        task.refresh_from_db()
        self.assertIsNone(task.completed_at)

    def test_customer_import_preserves_commercial_fields(self):
        self.customer.tax_id = "123"
        self.customer.save()
        import_client(self.connection, {"codigo_cliente_omie": 1, "razao_social": "Novo Nome", "cnpj_cpf": "123", "tags": [{"tag": "Cliente"}]})
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.notes, "Observação local")
        self.assertEqual(self.customer.instagram, "https://instagram.com/test")
        self.assertEqual(self.customer.linkedin, "https://linkedin.com/company/test")

    @patch("apps.integrations.omie.fetch_catalog")
    def test_catalog_repeat_updates_and_invalid_page_rolls_back(self, fetch):
        row = {"codigo_produto": 10, "descricao": "Produto", "codigo": "P1", "valor_unitario": "25.50"}
        fetch.return_value = ([row], 1)
        for _ in range(2):
            job = advance_job(OmieImportJob.objects.create(connection=self.connection, entity="products"))
            self.assertEqual(job.state, "complete")
        self.assertEqual(Product.objects.count(), 1)
        self.assertEqual(str(Product.objects.get().unit_price), "25.50")
        fetch.return_value = ([dict(row, codigo_produto=11), dict(row, codigo_produto=12, valor_unitario="invalid")], 1)
        job = advance_job(OmieImportJob.objects.create(connection=self.connection, entity="products"))
        self.assertEqual(job.state, "error")
        self.assertEqual(Product.objects.count(), 1)
        fetch.return_value = ([{"intListar": {"nCodServ": 50}, "cabecalho": {"cDescricao": "Instalação", "nPrecoUnit": 100}, "descricao": {"cDescrCompleta": "Completa"}}], 1)
        job = advance_job(OmieImportJob.objects.create(connection=self.connection, entity="services"))
        self.assertEqual(job.state, "complete")
        self.assertEqual(Service.objects.get().description, "Completa")
