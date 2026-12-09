from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.tasks.models import Task

class HomeJourneyTests(TestCase):
    def test_home_starts_with_hidden_menu_and_ordered_steps(self):
        company=Company.objects.create(name="Minha empresa")
        other=Company.objects.create(name="Outra")
        user=get_user_model().objects.create_superuser(username="home", password="test")
        self.client.force_login(user)
        session=self.client.session
        session["selected_company_id"]=company.pk
        session.save()
        Customer.objects.create(company=company,name="Cliente")
        Customer.objects.create(company=other,name="Outro")
        Task.objects.create(company=company,title="Aberta")
        Task.objects.create(company=company,title="Concluída",status="done")
        response=self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'class="home-focus"')
        self.assertContains(response,'aria-expanded="false" aria-controls="main-sidebar"')
        self.assertNotContains(response,'data-home-menu-backdrop')
        self.assertNotContains(response,'home-flow-direction')
        self.assertNotContains(response,'home-step-arrow')
        html=response.content.decode()
        positions=[html.index('class="home-step home-step-'+name+'"') for name in ('one','two','three','four')]
        self.assertEqual(positions,sorted(positions))
        self.assertEqual(response.context['counts']['customers'],1)
        self.assertEqual(response.context['counts']['tasks'],1)
        self.assertNotContains(response,'29 de setembro de 2026')
        self.assertNotContains(self.client.get(reverse('customers:list')),'class="home-focus"')
