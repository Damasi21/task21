from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from apps.companies.models import Company
from apps.configurations.models import KanbanColumn, Salesperson
from apps.customers.models import Customer
from .models import Opportunity


class KanbanTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Kanban")
        self.other = Company.objects.create(name="Outra")
        self.user = get_user_model().objects.create_superuser(username="board-test", email="test@example.com", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.first = KanbanColumn.objects.create(company=self.company, name="Entrada", score=10, position=1)
        self.second = KanbanColumn.objects.create(company=self.company, name="Proposta", score=50, position=2)
        self.foreign_column = KanbanColumn.objects.create(company=self.other, name="Etapa Estrangeira", score=99)
        self.seller = Salesperson.objects.create(company=self.company, name="Vendedor Teste")
        self.customer = Customer.objects.create(company=self.company, name="Empresa", suggested_name="Nome Sugerido", segment="Construção", salesperson=self.seller)
        self.item = Opportunity.objects.create(company=self.company, customer=self.customer, title="Oportunidade A", amount=100, kanban_column=self.first)
        self.unassigned = Opportunity.objects.create(company=self.company, customer=self.customer, title="Sem Coluna", amount=200)
        foreign_customer = Customer.objects.create(company=self.other, name="Cliente Estrangeiro")
        self.foreign = Opportunity.objects.create(company=self.other, customer=foreign_customer, title="Oportunidade Estrangeira", kanban_column=self.foreign_column)
        self.url = reverse("opportunities:kanban")

    def test_board_columns_counts_and_navigation(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Entrada")
        self.assertContains(response, "10 pontos")
        self.assertContains(response, "Nome Sugerido")
        self.assertContains(response, "Sem Coluna")
        self.assertNotContains(response, "Etapa Estrangeira")
        self.assertNotContains(response, "Oportunidade Estrangeira")
        self.assertEqual(response.context["total_count"], 2)
        self.assertEqual(response.context["total_amount"], Decimal("300"))
        self.assertEqual(response.context["board"][0]["cards"], [self.item])
        self.assertContains(self.client.get(reverse("dashboard:home")), f'href="{self.url}"')

    def test_combined_filters_and_empty(self):
        response = self.client.get(self.url, {"q": "Nome Sugerido", "salesperson": self.seller.pk, "segment": "Construção", "column": self.first.pk})
        self.assertEqual(response.context["total_count"], 1)
        self.assertContains(response, "Oportunidade A")
        self.assertNotContains(response, "Sem Coluna")
        response = self.client.get(self.url, {"column": "__empty__"})
        self.assertEqual(response.context["unassigned"], [self.unassigned])
        for filters in ({"q": "não existe"}, {"column": self.foreign_column.pk}, {"salesperson": "invalid"}):
            self.assertEqual(self.client.get(self.url, filters).context["total_count"], 0)

    def test_move_persists_and_does_not_change_legacy_stage(self):
        move_url = reverse("opportunities:move", args=[self.item.pk])
        self.assertEqual(self.client.get(move_url).status_code, 405)
        self.assertEqual(self.client.post(move_url, {"column": self.second.pk}).status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.kanban_column_id, self.second.pk)
        self.assertEqual(self.item.stage, "new")
        response = self.client.get(self.url)
        self.assertEqual(response.context["board"][1]["cards"], [self.item])

    def test_moving_is_company_scoped_and_requires_csrf(self):
        move_url = reverse("opportunities:move", args=[self.item.pk])
        self.assertEqual(self.client.post(move_url, {"column": self.foreign_column.pk}).status_code, 404)
        self.assertEqual(self.client.post(reverse("opportunities:move", args=[self.foreign.pk]), {"column": self.first.pk}).status_code, 404)
        self.assertEqual(self.client.post(move_url, {"column": "invalid"}).status_code, 400)
        self.second.is_active = False
        self.second.save()
        self.assertEqual(self.client.post(move_url, {"column": self.second.pk}).status_code, 404)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        session = csrf_client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.assertEqual(csrf_client.post(move_url, {"column": self.first.pk}).status_code, 403)

    def test_inactive_column_cards_remain_accessible_and_login_required(self):
        self.first.is_active = False
        self.first.save()
        response = self.client.get(self.url)
        self.assertIn(self.item, response.context["unassigned"])
        self.first.delete()
        self.second.delete()
        self.assertContains(self.client.get(self.url), "Nenhuma coluna configurada")
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
