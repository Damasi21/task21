from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.opportunities.models import Opportunity
from apps.proposals.models import Proposal
from apps.tasks.models import Task

class CustomerOverviewTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Empresa")
        self.other = Company.objects.create(name="Outra")
        self.user = get_user_model().objects.create_superuser(username="overview", password="test")
        self.client.force_login(self.user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.customer = Customer.objects.create(company=self.company, name="Cliente", linkedin="https://linkedin.com/company/example", instagram="https://instagram.com/example")

    def test_distinct_navigation_modes(self):
        normal = self.client.get(reverse("customers:list"))
        self.assertContains(normal, 'data-customer-url="' + reverse("customers:update", args=[self.customer.pk]) + '"')
        self.assertContains(normal, '>Visão 360º</a>')
        selection = self.client.get(reverse("customers:overview_list"))
        self.assertContains(selection, 'data-customer-url="' + reverse("customers:detail", args=[self.customer.pk]) + '"')
        self.assertNotContains(selection, '>Visão 360º</a>')
        self.assertNotContains(selection, '>Editar</a>')
        self.assertNotContains(selection, 'class="table-actions"')
        filtered = self.client.get(reverse("customers:overview_list"), {"q": "Cliente"})
        self.assertTrue(filtered.context["overview_mode"])
        self.assertContains(self.client.get(reverse("customers:update", args=[self.customer.pk])), 'data-social-field="id_linkedin" target="_blank"')

    def test_metrics_exclude_inactive_and_other_tenants(self):
        for stage, amount in [("new", 200), ("won", 500), ("lost", 100)]:
            Opportunity.objects.create(company=self.company, customer=self.customer, title=stage, stage=stage, amount=amount)
        Opportunity.objects.create(company=self.company, customer=self.customer, title="Inativa", amount=999, is_active=False)
        Opportunity.objects.create(company=self.other, customer=self.customer, title="Outra empresa", amount=999)
        Proposal.objects.create(company=self.company, customer=self.customer, code="P1", title="Proposta")
        for status, outcome in [("done", "effective"), ("done", "ineffective"), ("done", ""), ("todo", "")]:
            Task.objects.create(company=self.company, customer=self.customer, title="Tarefa", status=status, outcome=outcome)
        response = self.client.get(reverse("customers:detail", args=[self.customer.pk]))
        metrics = response.context["metrics"]
        self.assertEqual(metrics["total_amount"], Decimal("800"))
        self.assertEqual(metrics["won_amount"], Decimal("500"))
        self.assertEqual(metrics["lost_amount"], Decimal("100"))
        self.assertEqual(metrics["open_amount"], Decimal("200"))
        self.assertEqual(metrics["proposal_count"], 1)
        self.assertEqual((metrics["done"], metrics["effective"], metrics["ineffective"], metrics["unclassified"]), (3, 1, 1, 1))
        self.assertContains(response, "Abrir cadastro do cliente")

    def test_effectiveness_is_separate_and_cleared_on_reopen(self):
        data = {"title": "Contato", "customer": self.customer.pk, "assigned_to": self.user.pk, "priority": "medium", "status": "done", "outcome": "ineffective"}
        self.client.post(reverse("tasks:create"), data)
        task = Task.objects.get()
        self.assertEqual(task.outcome, "ineffective")
        data["status"] = "todo"
        self.client.post(reverse("tasks:update", args=[task.pk]), data)
        task.refresh_from_db()
        self.assertEqual(task.outcome, "")
        self.assertIsNone(task.completed_at)

    def test_empty_metrics(self):
        response = self.client.get(reverse("customers:detail", args=[self.customer.pk]))
        self.assertEqual(response.context["metrics"]["effective_percent"], 0)
        self.assertEqual(response.context["metrics"]["total_amount"], 0)

    def test_contacts_and_history_tab_counts_are_scoped_and_history_keeps_display_limit(self):
        from django.utils import timezone
        from apps.contacts.models import Contact
        from apps.interactions.models import Interaction
        Contact.objects.create(company=self.company,customer=self.customer,name='Ativo')
        Contact.objects.create(company=self.company,customer=self.customer,name='Inativo',is_active=False)
        Contact.objects.create(company=self.other,customer=self.customer,name='Privado')
        Interaction.objects.bulk_create([Interaction(company=self.company,customer=self.customer,channel='note',occurred_at=timezone.now(),subject=str(index)) for index in range(101)])
        Interaction.objects.create(company=self.other,customer=self.customer,channel='note',occurred_at=timezone.now(),subject='Privado')
        response=self.client.get(reverse('customers:detail',args=[self.customer.pk]))
        self.assertEqual(response.context['metrics']['contact_count'],1)
        self.assertEqual(response.context['metrics']['interaction_count'],101)
        self.assertEqual(len(response.context['interactions']),100)
