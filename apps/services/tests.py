from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from .models import Service


class ServiceTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Serviços')
        self.other = Company.objects.create(name='Outra')
        self.client.force_login(get_user_model().objects.create_superuser(username='service-test', password='test'))
        session = self.client.session
        session['selected_company_id'] = self.company.pk
        session.save()
        self.data = {'code': 'srv-001', 'name': 'Instalação', 'base_price': '150.50', 'category': 'Manutenção', 'description': 'Serviço técnico', 'nbs_code': '001234567', 'taxation_type': 'Tributado', 'municipal_service_code': '0001', 'iss_rate': '2.50'}

    def test_create_edit_and_uppercase(self):
        self.assertRedirects(self.client.post(reverse('services:create'), self.data), reverse('services:list'))
        service = Service.objects.get()
        self.assertEqual(service.company_id, self.company.pk)
        for name in Service.UPPERCASE_FIELDS:
            self.assertEqual(getattr(service, name), self.data[name].upper())
        self.assertEqual(str(service.iss_rate), '2.50')
        response = self.client.get(reverse('services:update', args=[service.pk]))
        self.assertContains(response, 'Tributos e Outras características')
        self.assertContains(response, 'Código do serviço no município')
        self.assertEqual(self.client.post(reverse('services:update', args=[service.pk]), dict(self.data, iss_rate='', name='Revisão')).status_code, 302)
        service.refresh_from_db()
        self.assertIsNone(service.iss_rate)
        self.assertEqual(service.name, 'REVISÃO')

    def test_required_fields_and_numeric_limits(self):
        for name in ['code', 'name', 'base_price']:
            response = self.client.post(reverse('services:create'), dict(self.data, **{name: ''}))
            self.assertIn(name, response.context['form'].errors)
        for name, value in [('base_price', '-1'), ('iss_rate', '-1'), ('iss_rate', '101')]:
            response = self.client.post(reverse('services:create'), dict(self.data, **{name: value}))
            self.assertIn(name, response.context['form'].errors)
        self.assertFalse(Service.objects.exists())

    def test_list_search_navigation_and_tenant_isolation(self):
        own = Service.objects.create(company=self.company, name='Serviço próprio', code='COD-1')
        foreign = Service.objects.create(company=self.other, name='Serviço estrangeiro')
        response = self.client.get(reverse('services:list'), {'q': 'COD-1'})
        self.assertContains(response, own.name)
        self.assertContains(response, 'data-service-url=')
        self.assertNotContains(response, foreign.name)
        url = reverse('services:update', args=[foreign.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.data).status_code, 404)
        own.is_active = False
        own.save(update_fields=['is_active'])
        self.assertEqual(self.client.get(reverse('services:update', args=[own.pk])).status_code, 404)
