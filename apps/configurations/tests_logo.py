from io import BytesIO
from tempfile import TemporaryDirectory
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from apps.companies.models import Company


class CompanyLogoTests(TestCase):
    def test_upload_branding_is_scoped_and_remove_restores_default(self):
        company = Company.objects.create(name='Empresa A')
        other = Company.objects.create(name='Empresa B')
        self.client.force_login(get_user_model().objects.create_superuser(username='logo-test', password='test'))
        session = self.client.session
        session['selected_company_id'] = company.pk
        session.save()
        url = reverse('configurations:company_logo')
        self.assertContains(self.client.get(reverse('configurations:parameters')), url)
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            data = BytesIO()
            Image.new('RGB', (20, 10)).save(data, format='PNG')
            response = self.client.post(url, {'company': other.pk, 'logo': SimpleUploadedFile('logo.png', data.getvalue(), content_type='image/png')})
            self.assertRedirects(response, url)
            company.refresh_from_db()
            other.refresh_from_db()
            self.assertTrue(company.logo)
            self.assertFalse(other.logo)
            self.assertContains(self.client.get(url), company.logo.url)
            session = self.client.session
            session['selected_company_id'] = other.pk
            session.save()
            response = self.client.get(url)
            self.assertNotContains(response, company.logo.url)
            self.assertContains(response, '/media/task21_semfundo.png')
            session = self.client.session
            session['selected_company_id'] = company.pk
            session.save()
            self.assertRedirects(self.client.post(url, {'remove_logo': 'on'}), url)
            company.refresh_from_db()
            self.assertFalse(company.logo)
            self.assertContains(self.client.get(url), '/media/task21_semfundo.png')
            response = self.client.post(url, {'logo': SimpleUploadedFile('bad.png', b'invalid', content_type='image/png')})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context['logo_form'].errors)
