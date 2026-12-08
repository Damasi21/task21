from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.companies.models import Company
from apps.integrations.models import IntegrationConnection


class OmieConfigurationTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Empresa Teste")
        self.other_company = Company.objects.create(name="Outra Empresa")
        user = get_user_model().objects.create_superuser(username="omie-test", password="test-password", email="test@example.com")
        self.client.force_login(user)
        session = self.client.session
        session["selected_company_id"] = self.company.pk
        session.save()
        self.url = reverse("configurations:omie")

    def test_card_and_new_configuration(self):
        self.assertContains(self.client.get(reverse("configurations:parameters")), self.url)
        self.assertContains(self.client.get(self.url), "App Secret")
        response = self.client.post(self.url, {"app_key": "TestKEY123", "app_secret": "TestSECRET456", "customers": "on", "services": "on"}, follow=True)
        self.assertRedirects(response, self.url)
        self.assertContains(response, "Salvo com sucesso")
        connection = IntegrationConnection.objects.get(company=self.company, provider="omie")
        self.assertEqual(connection.credentials, {"app_key": "TestKEY123", "app_secret": "TestSECRET456"})
        self.assertEqual(connection.settings, {"customers": True, "products": False, "services": True})
        self.assertEqual(connection.status, IntegrationConnection.Status.DISCONNECTED)
        self.assertIsNone(connection.last_sync_at)
        response = self.client.get(self.url)
        self.assertNotContains(response, "TestKEY123")
        self.assertNotContains(response, "TestSECRET456")

    def test_edit_preserves_blank_keys_and_other_company(self):
        own = IntegrationConnection.objects.create(company=self.company, provider="omie", name="OMIE", credentials={"app_key": "OriginalKEY", "app_secret": "OriginalSECRET"})
        other = IntegrationConnection.objects.create(company=self.other_company, provider="omie", name="OMIE", credentials={"app_key": "OtherKEY", "app_secret": "OtherSECRET"})
        self.assertRedirects(self.client.post(self.url, {"products": "on"}), self.url)
        own.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(own.credentials, {"app_key": "OriginalKEY", "app_secret": "OriginalSECRET"})
        self.assertEqual(own.settings, {"customers": False, "products": True, "services": False})
        self.assertEqual(other.credentials["app_key"], "OtherKEY")
        self.assertEqual(other.settings, {})
        self.assertEqual(IntegrationConnection.objects.filter(company=self.company).count(), 1)
        self.assertRedirects(self.client.post(self.url, {"app_secret": "ReplacementSECRET"}), self.url)
        own.refresh_from_db()
        self.assertEqual(own.credentials, {"app_key": "OriginalKEY", "app_secret": "ReplacementSECRET"})

    def test_new_configuration_requires_both_keys_without_echoing_secret(self):
        response = self.client.post(self.url, {"app_secret": "PrivateSECRET"})
        self.assertContains(response, "Informe esta chave.")
        self.assertNotContains(response, "PrivateSECRET")
        self.assertFalse(IntegrationConnection.objects.filter(company=self.company).exists())

    def test_login_required(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(IntegrationConnection.objects.exists())
