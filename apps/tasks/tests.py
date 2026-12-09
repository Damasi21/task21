from datetime import datetime
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth import get_user_model
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.opportunities.models import Opportunity
from .models import Task

class TaskRegistrationTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="CRM")
        self.user = get_user_model().objects.create_superuser(username="task-form", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.customer = Customer.objects.create(company=self.company, name="Cliente")
        self.opportunity = Opportunity.objects.create(company=self.company, customer=self.customer, title="Venda")
        self.data = {"customer": self.customer.pk, "title": "Ligar para cliente", "task_date": "2026-12-10", "task_time": "14:30", "assigned_to": self.user.pk, "task_type": "call", "urgent": "on", "outcome": "no_response", "description": "Retornar amanhã"}

    def test_save_and_complete_are_distinct_and_datetime_roundtrips(self):
        response = self.client.post(reverse("tasks:create"), {**self.data, "action": "save"})
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get()
        self.assertEqual((task.status, task.outcome, task.task_type, task.priority), ("todo", "no_response", "call", "urgent"))
        self.assertIsNone(task.completed_at)
        local = timezone.localtime(task.due_at)
        self.assertEqual((local.year, local.month, local.day, local.hour, local.minute), (2026, 12, 10, 14, 30))
        response = self.client.get(reverse("tasks:update", args=[task.pk]))
        self.assertContains(response, 'value="2026-12-10"')
        self.assertContains(response, 'value="14:30"')
        data = {**self.data, "action": "complete", "outcome": "effective"}
        data.pop("urgent")
        self.client.post(reverse("tasks:update", args=[task.pk]), data)
        task.refresh_from_db()
        self.assertEqual((task.status, task.outcome, task.priority), ("done", "effective", "medium"))
        self.assertIsNotNone(task.completed_at)

    def test_partial_datetime_and_unknown_types_are_rejected(self):
        for change in ({"task_time": ""}, {"task_type": "unknown"}, {"task_date": "invalid"}):
            response = self.client.post(reverse("tasks:create"), {**self.data, **change})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(Task.objects.exists())

    def test_schedule_next_preserves_customer_and_negotiation(self):
        response = self.client.post(reverse("tasks:create"), {**self.data, "task_type": "meeting", "opportunity": self.opportunity.pk, "action": "schedule_next"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("customer=" + str(self.customer.pk), response.url)
        self.assertIn("opportunity=" + str(self.opportunity.pk), response.url)
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(Task.objects.get().task_type, "meeting")
        self.assertContains(self.client.get(response.url), "reuniao.png")

    def test_negotiation_uses_same_form_and_preserves_associations(self):
        url = reverse("opportunities:task_create", args=[self.opportunity.pk])
        self.assertContains(self.client.get(url), 'name="task_type"')
        response = self.client.post(url, {**self.data, "task_type": "in_person", "outcome": "busy", "action": "complete"})
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get()
        self.assertEqual((task.customer_id, task.opportunity_id, task.task_type, task.status, task.outcome), (self.customer.pk, self.opportunity.pk, "in_person", "done", "busy"))
        metrics = self.client.get(reverse("customers:detail", args=[self.customer.pk])).context["metrics"]
        self.assertEqual(metrics["ineffective"], 1)
        self.assertEqual(metrics["unclassified"], 0)

    def test_task_list_uses_suggested_name_and_separate_columns(self):
        self.customer.suggested_name = "Nome Comercial"
        self.customer.save()
        Task.objects.create(company=self.company, customer=self.customer, title="Confirmar reunião", task_type="meeting", due_at=timezone.now(), status="done")
        url = reverse("tasks:list")
        response = self.client.get(url, {"q": "Nome Comercial"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<span class="module-eyebrow">Tarefas</span>', html=True)
        for column in ("Assunto", "Cliente", "Data da tarefa", "Tipo de tarefa", "Status"):
            self.assertContains(response, f"<th>{column}</th>", html=True)
        self.assertContains(response, "Confirmar reunião")
        self.assertContains(response, "Nome Comercial")
        self.assertContains(response, "Reunião")
        self.assertContains(response, "Concluída")
        self.assertNotContains(self.client.get(url, {"status": "todo"}), "Confirmar reunião")

    def test_deadline_badges_use_local_day_and_preserve_final_states(self):
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        now = datetime(2026, 12, 10, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        task = Task(status="todo")
        self.assertEqual(task.get_display_status(now)["color"], "open")
        task.due_at = now + timedelta(hours=1)
        self.assertEqual(task.get_display_status(now)["color"], "open")
        task.due_at = now - timedelta(seconds=1)
        self.assertEqual(task.get_display_status(now), {"color": "overdue", "label": "Atrasada"})
        task.status = "done"
        self.assertEqual(task.get_display_status(now)["color"], "done")
        task.status = "canceled"
        self.assertEqual(task.get_display_status(now)["color"], "canceled")
        task.status = "pending"
        task.due_at = now + timedelta(days=1)
        self.assertEqual(task.get_display_status(now), {"color": "future", "label": "Futura"})
        # UTC midnight is still the same calendar day in São Paulo.
        now = datetime(2026, 12, 10, 20, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        task.due_at = now + timedelta(hours=2)
        self.assertEqual(task.get_display_status(now)["color"], "open")

    def test_task_list_renders_overdue_badge_without_changing_saved_status(self):
        from datetime import timedelta
        task = Task.objects.create(company=self.company, customer=self.customer, title="Retorno vencido", status="todo", due_at=timezone.now()-timedelta(hours=1))
        response = self.client.get(reverse("tasks:list"))
        self.assertContains(response, "task-status-overdue")
        self.assertContains(response, "Atrasada")
        task.refresh_from_db()
        self.assertEqual(task.status, "todo")

    def test_negotiation_precedes_customer_and_can_supply_it_on_save(self):
        response = self.client.get(reverse("tasks:create"))
        html = response.content.decode()
        self.assertLess(html.index('id="id_opportunity"'), html.index('id="id_customer"'))
        self.assertEqual(html.count('id="id_opportunity"'), 1)
        self.assertContains(response, 'data-customer-id="' + str(self.customer.pk) + '"')
        data = {**self.data, "opportunity": self.opportunity.pk}
        data.pop("customer")  # Disabled auto-filled field is not sent by the browser.
        self.assertEqual(self.client.post(reverse("tasks:create"), data).status_code, 302)
        task = Task.objects.get()
        self.assertEqual((task.opportunity_id, task.customer_id), (self.opportunity.pk, self.customer.pk))

    def test_conflicting_customer_is_rejected_but_relationship_task_is_allowed(self):
        other = Customer.objects.create(company=self.company, name="Outro Cliente")
        response = self.client.post(reverse("tasks:create"), {**self.data, "opportunity": self.opportunity.pk, "customer": other.pk})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Task.objects.exists())
        self.assertEqual(self.client.post(reverse("tasks:create"), self.data).status_code, 302)
        task = Task.objects.get()
        self.assertIsNone(task.opportunity_id)
        self.assertEqual(task.customer_id, self.customer.pk)
