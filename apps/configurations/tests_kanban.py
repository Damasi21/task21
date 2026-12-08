from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.companies.models import Company
from .models import KanbanColumn


class KanbanConfigurationTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Empresa Kan Ban")
        self.other = Company.objects.create(name="Outra Empresa")
        user = get_user_model().objects.create_superuser(username="kanban-test", email="test@example.com", password="test")
        self.client.force_login(user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.url = reverse("configurations:kanban")

    def test_card_and_create_edit(self):
        self.assertContains(self.client.get(reverse("configurations:home")), self.url)
        response = self.client.post(self.url, {"action": "create", "name": "EM NEGOCIACAO", "score": "25"}, follow=True)
        self.assertContains(response, "Salvo com sucesso")
        item = KanbanColumn.objects.get(company=self.company)
        self.assertEqual((item.name, item.score, item.position), ("Em Negociacao", 25, 1))
        self.assertRedirects(self.client.post(self.url, {"action": "update", "item_id": item.pk, "name": "PROPOSTA", "score": "50"}), self.url)
        item.refresh_from_db()
        self.assertEqual((item.name, item.score, item.position), ("Proposta", 50, 1))

    def test_limit_ten_allows_edit_and_deletion_frees_slot(self):
        for index in range(10):
            self.assertEqual(self.client.post(self.url, {"action": "create", "name": f"Etapa {index}", "score": index}).status_code, 302)
        response = self.client.post(self.url, {"action": "create", "name": "Excedente", "score": 10})
        self.assertContains(response, "no máximo 10 colunas")
        self.assertEqual(KanbanColumn.objects.filter(company=self.company, is_active=True).count(), 10)
        item = KanbanColumn.objects.filter(company=self.company).first()
        self.assertRedirects(self.client.post(self.url, {"action": "update", "item_id": item.pk, "name": "Alterada", "score": 100}), self.url)
        self.assertRedirects(self.client.post(self.url, {"action": "delete", "item_id": item.pk}), self.url)
        item.refresh_from_db()
        self.assertFalse(item.is_active)
        self.assertRedirects(self.client.post(self.url, {"action": "create", "name": "Nova", "score": 0}), self.url)
        self.assertEqual(KanbanColumn.objects.filter(company=self.company, is_active=True).count(), 10)

    def test_validation_and_duplicate_names(self):
        self.client.post(self.url, {"action": "create", "name": "Etapa", "score": 0})
        for score in ("-1", "1.5", "texto", "2147483648"):
            self.assertEqual(self.client.post(self.url, {"action": "create", "name": "Outra", "score": score}).status_code, 200)
        self.assertContains(self.client.post(self.url, {"action": "create", "name": "ETAPA", "score": 10}), "Já existe uma coluna")
        self.assertEqual(KanbanColumn.objects.count(), 1)

    def test_tenant_isolation_and_authentication(self):
        foreign = KanbanColumn.objects.create(company=self.other, name="Coluna Estrangeira", score=8)
        self.assertNotContains(self.client.get(self.url), foreign.name)
        for action in ("delete", "update"):
            self.assertEqual(self.client.post(self.url, {"action": action, "item_id": foreign.pk, "name": "Alterar", "score": 1}).status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual((foreign.name, foreign.score, foreign.is_active), ("Coluna Estrangeira", 8, True))
        self.assertEqual(self.client.post(self.url, {"action": "delete", "item_id": "invalid"}).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
