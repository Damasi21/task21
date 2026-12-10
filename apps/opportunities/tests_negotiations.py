from datetime import timedelta
from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.companies.models import Company
from apps.configurations.models import KanbanColumn
from apps.customers.models import Customer
from apps.contacts.models import Contact
from apps.tasks.models import Task
from apps.proposals.models import Proposal
from apps.whatsapp.models import WhatsAppMessage
from .models import Opportunity


class NegotiationTests(TestCase):
    def test_temperature_can_be_saved_changed_and_rejects_unknown_values(self):
        url = reverse("opportunities:update", args=[self.item.pk])
        data = {"title": self.item.title, "customer": self.customer.pk, "amount": "10", "temperature": "hot"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.item.refresh_from_db()
        self.assertEqual(self.item.temperature, "hot")
        self.assertContains(self.client.get(self.detail), "Quente")
        data["temperature"] = "unknown"
        self.assertEqual(self.client.post(url, data).status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.temperature, "hot")
        data["temperature"] = "cold"
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.item.refresh_from_db()
        self.assertEqual(self.item.temperature, "cold")

    def test_age_uses_local_calendar_dates_and_original_inclusion(self):
        with timezone.override("America/Sao_Paulo"):
            # UTC December 2 is still December 1 in São Paulo.
            created = datetime(2026, 12, 2, 1, tzinfo=datetime_timezone.utc)
            Opportunity.objects.filter(pk=self.item.pk).update(created_at=created)
            self.item.refresh_from_db()
            with patch("apps.opportunities.models.timezone.now", return_value=datetime(2026, 12, 10, 15, tzinfo=datetime_timezone.utc)):
                self.assertEqual(self.item.days_since_creation, 9)
                response = self.client.get(self.detail)
                self.assertContains(response, "9 dias")
                self.assertContains(response, "Tempo de negociação")
                self.assertNotContains(response, "Incluída em")
                self.assertContains(response, "Não informada")
            with patch("apps.opportunities.models.timezone.now", return_value=created):
                self.assertEqual(self.item.days_since_creation, 0)

    def setUp(self):
        self.company = Company.objects.create(name="Negociações")
        self.other = Company.objects.create(name="Outra")
        self.user = get_user_model().objects.create_superuser(username="neg-test", email="test@example.com", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.customer = Customer.objects.create(company=self.company, name="Empresa", suggested_name="Cliente Sugerido")
        self.foreign_customer = Customer.objects.create(company=self.other, name="Outra Cliente")
        self.column = KanbanColumn.objects.create(company=self.company, name="Entrada", score=10)
        self.foreign_column = KanbanColumn.objects.create(company=self.other, name="Outra Etapa")
        self.item = Opportunity.objects.create(company=self.company, customer=self.customer, title="Negociação Teste", kanban_column=self.column)
        self.contact = Contact.objects.create(company=self.company, customer=self.customer, name="Maria", whatsapp="(11) 99999-1234", is_primary=True)
        self.second_contact = Contact.objects.create(company=self.company, customer=self.customer, name="João", whatsapp="(11) 98888-1234")
        self.detail = reverse("opportunities:detail", args=[self.item.pk])

    def test_create_and_edit_are_tenant_scoped(self):
        url = reverse("opportunities:create")
        response = self.client.post(url, {"title": "NOVA NEGOCIACAO", "customer": self.customer.pk, "kanban_column": self.column.pk, "amount": "1500.50", "description": "INFORMACOES"})
        created = Opportunity.objects.get(title="Nova Negociacao")
        self.assertRedirects(response, reverse("opportunities:detail", args=[created.pk]))
        self.assertEqual((created.company_id, created.owner_id, created.kanban_column_id), (self.company.pk, self.user.pk, self.column.pk))
        for customer, column in ((self.foreign_customer, self.column), (self.customer, self.foreign_column)):
            self.assertEqual(self.client.post(url, {"title": "Inválida", "customer": customer.pk, "kanban_column": column.pk, "amount": 1}).status_code, 200)
        self.assertEqual(Opportunity.objects.count(), 2)
        self.client.post(reverse("opportunities:update", args=[created.pk]), {"title": "EDITADA", "customer": self.foreign_customer.pk, "kanban_column": self.column.pk, "amount": "2"})
        created.refresh_from_db()
        self.assertEqual((created.title, created.customer_id), ("Editada", self.customer.pk))

    def test_customer_modal_search_paginates_and_excludes_other_companies(self):
        url = reverse("opportunities:customer_search")
        data = self.client.get(url, {"q": "Sugerido"}).json()
        self.assertEqual(data["customers"], [{"id": self.customer.pk, "name": "Cliente Sugerido", "trading_name": "", "tax_id": ""}])
        self.assertEqual(self.client.get(url, {"q": "Outra Cliente"}).json()["total"], 0)
        for index in range(31):
            Customer.objects.create(company=self.company, name=f"Cliente {index}")
        data = self.client.get(url).json()
        self.assertEqual((len(data["customers"]), data["total"], data["has_next"]), (30, 32, True))
        self.assertEqual(len(self.client.get(url, {"page": 2}).json()["customers"]), 2)
        self.assertContains(self.client.get(reverse("opportunities:create")), "Selecionar cliente")

    def test_empty_title_uses_selected_customer_and_validation_keeps_selection(self):
        url = reverse("opportunities:create")
        data = {"customer": self.customer.pk, "title": "  ", "kanban_column": self.column.pk, "amount": "1"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertTrue(Opportunity.objects.filter(title="Cliente Sugerido", customer=self.customer).exists())
        data.update(title="Título Definido", amount="-1")
        response = self.client.post(url, data)
        self.assertEqual(response.context["selected_customer_name"], "Cliente Sugerido")
        self.assertEqual(response.context["form"]["title"].value(), "Título Definido")
        data["amount"] = "2"
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertTrue(Opportunity.objects.filter(title="Título Definido").exists())

    def test_tasks_can_be_created_and_completed_inside_negotiation(self):
        response = self.client.post(reverse("opportunities:task_create", args=[self.item.pk]), {"title": "RETORNAR CONTATO", "priority": "high", "status": "todo", "assigned_to": self.user.pk, "description": "AGENDAR"})
        self.assertRedirects(response, self.detail)
        task = Task.objects.get()
        self.assertEqual((task.title, task.opportunity_id, task.customer_id, task.company_id, task.assigned_to_id),
            ("Retornar Contato", self.item.pk, self.customer.pk, self.company.pk, self.user.pk))
        self.assertContains(self.client.get(self.detail), task.title)
        complete = reverse("opportunities:task_complete", args=[self.item.pk, task.pk])
        self.assertRedirects(self.client.post(complete), self.detail)
        task.refresh_from_db()
        self.assertEqual(task.status, "done")
        self.assertIsNotNone(task.completed_at)
        self.assertEqual(self.client.get(complete).status_code, 405)

    def test_details_and_cards_show_client_tasks_proposals_and_contacts(self):
        Task.objects.create(company=self.company, customer=self.customer, opportunity=self.item, title="Tarefa vinculada")
        Proposal.objects.create(company=self.company, customer=self.customer, opportunity=self.item, code="P1", title="Proposta Atual", status="sent")
        Proposal.objects.create(company=self.company, customer=self.customer, code="P2", title="Proposta antiga", status="draft", valid_until=timezone.localdate()-timedelta(days=1))
        foreign_negotiation = Opportunity.objects.create(company=self.other, customer=self.foreign_customer, title="Negociação Estrangeira")
        Proposal.objects.create(company=self.other, customer=self.foreign_customer, opportunity=foreign_negotiation, code="P3", title="Proposta Estrangeira", status="sent")
        response = self.client.get(self.detail)
        for text in ("Cliente Sugerido", "Tarefa vinculada", "Proposta Atual", "Maria", "João"):
            self.assertContains(response, text)
        self.assertNotContains(response, "Proposta Estrangeira")
        self.assertEqual(len(response.context["negotiation"].current_proposals), 1)
        board = self.client.get(reverse("opportunities:kanban"))
        self.assertNotContains(board, "proposta em andamento")
        self.assertNotContains(board, "Propostas em andamento")
        self.assertNotContains(board, "kanban-move-select")
        self.assertContains(board, 'draggable="true"')
        self.assertContains(board, f'?contact={self.contact.pk}')
        listing = self.client.get(reverse("opportunities:list"))
        self.assertContains(listing, "Negociação Teste")
        self.assertContains(listing, 'class="data-table"')
        self.assertNotContains(listing, 'class="kanban-card"')

    def test_foreign_negotiations_tasks_and_contacts_are_inaccessible(self):
        foreign = Opportunity.objects.create(company=self.other, customer=self.foreign_customer, title="Negociação Estrangeira")
        self.assertEqual(self.client.get(reverse("opportunities:detail", args=[foreign.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("opportunities:list")), foreign.title)
        foreign_task = Task.objects.create(company=self.other, customer=self.foreign_customer, opportunity=self.item, title="Tarefa Estrangeira")
        self.assertEqual(self.client.post(reverse("opportunities:task_complete", args=[self.item.pk, foreign_task.pk])).status_code, 404)
        self.assertNotContains(self.client.get(self.detail), foreign_task.title)
        foreign_contact = Contact.objects.create(company=self.other, customer=self.foreign_customer, name="Contato Estrangeiro")
        self.assertEqual(self.client.get(reverse("whatsapp:chat_customer", args=[self.customer.pk]), {"contact": foreign_contact.pk}).status_code, 404)

    def test_whatsapp_opens_exact_contact_and_message_keeps_recipient(self):
        WhatsAppMessage.objects.create(company=self.company, customer=self.customer, contact=self.contact, direction="inbound", content="Mensagem Maria")
        WhatsAppMessage.objects.create(company=self.company, customer=self.customer, contact=self.second_contact, direction="inbound", content="Mensagem João")
        url = reverse("whatsapp:chat_customer", args=[self.customer.pk])
        response = self.client.get(url, {"contact": self.contact.pk})
        self.assertEqual(response.context["selected_contact"], self.contact)
        self.assertEqual([message.content for message in response.context["thread"]], ["Mensagem Maria"])
        response = self.client.post(reverse("whatsapp:send", args=[self.customer.pk]), {"content": "Resposta", "contact": self.contact.pk})
        self.assertRedirects(response, url + f"?contact={self.contact.pk}")
        message = WhatsAppMessage.objects.get(content="Resposta")
        self.assertEqual(message.contact_id, self.contact.pk)
        self.assertEqual(message.status, "queued")
