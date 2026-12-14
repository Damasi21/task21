from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.tasks.models import Task
from apps.proposals.models import Proposal
from .models import Opportunity


class NegotiationWorkspaceTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Workspace")
        self.user = get_user_model().objects.create_superuser(username="workspace", email="test@example.com", password="test")
        self.foreign_user = get_user_model().objects.create_user(username="outside", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.customer = Customer.objects.create(company=self.company, name="Cliente")
        self.item = Opportunity.objects.create(company=self.company, customer=self.customer, title="Negociação")
        self.detail = reverse("opportunities:detail", args=[self.item.pk])

    def test_number_is_fixed_and_searchable(self):
        number = self.item.number
        self.item.title = "Renomeada"
        self.item.save()
        self.item.refresh_from_db()
        self.assertEqual(number, self.item.number)
        self.assertEqual(number, f"{self.item.pk:06d}")
        self.assertContains(self.client.get(self.detail), f"Nº {number}")
        self.assertContains(self.client.get(reverse("opportunities:list"), {"q": number}), "Renomeada")

    def test_one_proposal_link_and_tab_layout(self):
        first = Proposal.objects.create(company=self.company, customer=self.customer, code="P1", title="Proposta Única")
        second = Proposal.objects.create(company=self.company, customer=self.customer, code="P2", title="Outra Proposta")
        link = reverse("opportunities:link_proposal", args=[self.item.pk])
        self.assertRedirects(self.client.post(link, {"proposal": first.pk}), self.detail + "?tab=proposals")
        first.refresh_from_db()
        self.assertEqual(first.opportunity_id, self.item.pk)
        self.client.post(link, {"proposal": second.pk})
        second.refresh_from_db()
        self.assertIsNone(second.opportunity_id)
        response = self.client.get(self.detail)
        self.assertContains(response, "Proposta Única")
        self.assertNotContains(response, "Outra Proposta")
        self.assertContains(response, "negotiation-client-top")
        self.assertContains(response, "negotiation-tab-panels")
        self.assertContains(response, "Nova tarefa")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Proposal.objects.create(company=self.company, customer=self.customer, opportunity=self.item, code="P3", title="Duplicada")

    def test_task_fields_creation_completion_and_reopening(self):
        create = reverse("opportunities:task_create", args=[self.item.pk])
        response = self.client.get(create)
        for label in ("Registro de tarefa", "Cliente", "Assunto", "Data da tarefa", "Horário", "Responsável", "Urgente", "Tipo de tarefa", "Ligação", "WhatsApp", "E-mail", "Presencial", "Sem resposta", "Ocupado", "Concluir tarefa", "Descrição da tarefa"):
            self.assertContains(response, label)
        data = {"title": "TAREFA", "description": "texto livre: API e WhatsApp.\nsem converter", "priority": "high", "status": "pending", "assigned_to": self.user.pk, "due_at": "2026-10-06T15:30"}
        self.assertRedirects(self.client.post(create, data), self.detail)
        task = Task.objects.get(opportunity=self.item)
        self.assertEqual(task.description, data["description"])
        self.assertEqual(task.title, "Tarefa")
        self.assertContains(self.client.get(self.detail), "data-task-url=")
        self.assertEqual((task.priority, task.status, task.assigned_to_id), ("high", "pending", self.user.pk))
        self.assertIsNone(task.completed_at)
        created = task.created_at
        update = reverse("opportunities:task_update", args=[self.item.pk, task.pk])
        data.update(status="done", creation_date="2000-01-01T01:00")
        self.assertRedirects(self.client.post(update, data), self.detail)
        task.refresh_from_db()
        self.assertIsNotNone(task.completed_at)
        self.assertEqual(task.created_at, created)
        data["status"] = "todo"
        self.client.post(update, data)
        task.refresh_from_db()
        self.assertIsNone(task.completed_at)
        self.assertEqual(task.status, "todo")

    def test_linking_and_responsible_are_scoped(self):
        other_customer = Customer.objects.create(company=self.company, name="Outro Cliente")
        wrong = Proposal.objects.create(company=self.company, customer=other_customer, code="P4", title="Outro Cliente")
        self.assertEqual(self.client.post(reverse("opportunities:link_proposal", args=[self.item.pk]), {"proposal": wrong.pk}).status_code, 404)
        create = reverse("opportunities:task_create", args=[self.item.pk])
        response = self.client.post(create, {"title": "Inválida", "priority": "low", "status": "todo", "assigned_to": self.foreign_user.pk})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.filter(opportunity=self.item).exists())
