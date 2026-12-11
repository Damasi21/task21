from io import BytesIO
from tempfile import TemporaryDirectory
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from apps.companies.models import Company
from .models import Product


class ProductTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Produtos')
        self.other = Company.objects.create(name='Outra')
        self.user = get_user_model().objects.create_superuser(username='products-test', password='test')
        self.client.force_login(self.user)
        session = self.client.session
        session['selected_company_id'] = self.company.pk
        session.save()
        self.data = {'sku': '0001', 'name': 'Produto', 'unit': 'UN', 'unit_price': '12.50', 'category': 'Família', 'description': 'Detalhes', 'ncm': '00123456', 'sped_item': '00', 'merchandise_origin': 'Nacional', 'cest': '0012345', 'ean_gtin': '0123456789012'}

    def test_required_fields_and_negative_price(self):
        for field in ('sku', 'name', 'unit', 'unit_price'):
            data = self.data.copy()
            data[field] = ''
            response = self.client.post(reverse('products:create'), data)
            self.assertIn(field, response.context['form'].errors)
        data = dict(self.data, unit_price='-1')
        self.assertIn('unit_price', self.client.post(reverse('products:create'), data).context['form'].errors)
        self.assertFalse(Product.objects.exists())

    def test_create_edit_preserves_codes_and_photo(self):
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            content = BytesIO()
            Image.new('RGB', (10, 10)).save(content, format='PNG')
            data = dict(self.data, image=SimpleUploadedFile('produto.png', content.getvalue(), content_type='image/png'))
            self.assertRedirects(self.client.post(reverse('products:create'), data), reverse('products:list'))
            product = Product.objects.get()
            self.assertEqual(product.company_id, self.company.pk)
            self.assertEqual((product.ncm, product.ean_gtin), ('00123456', '0123456789012'))
            image_name = product.image.name
            self.assertTrue(product.image.storage.exists(image_name))
            self.assertEqual(self.client.post(reverse('products:update', args=[product.pk]), dict(self.data, name='Editado')).status_code, 302)
            product.refresh_from_db()
            self.assertEqual((product.name, product.image.name), ('EDITADO', image_name))
            response = self.client.get(reverse('products:update', args=[product.pk]))
            self.assertContains(response, 'Tributos e Outras características')
            self.assertContains(response, 'multipart/form-data')
            self.assertContains(response, 'Editar foto')
            self.assertContains(response, 'Deletar foto')
            self.assertEqual(self.client.post(reverse('products:update', args=[product.pk]), dict(self.data, **{'image-clear': 'on'})).status_code, 302)
            product.refresh_from_db()
            self.assertFalse(product.image)


    def test_list_search_and_tenant_isolation(self):
        own = Product.objects.create(company=self.company, name='PRÓPRIO', sku='COD-9')
        foreign = Product.objects.create(company=self.other, name='Estrangeiro')
        response = self.client.get(reverse('products:list'), {'q': 'COD-9'})
        self.assertContains(response, 'PRÓPRIO')
        self.assertContains(response, 'data-product-url=')
        self.assertNotContains(response, 'Estrangeiro')
        self.assertEqual(self.client.get(reverse('products:update', args=[foreign.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('products:update', args=[foreign.pk]), self.data).status_code, 404)
        self.assertEqual(Product.objects.get(pk=own.pk).name, 'PRÓPRIO')

    def test_uppercase_on_form_and_model_save(self):
        response = self.client.post(reverse('products:create'), self.data)
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get()
        for name in Product.UPPERCASE_FIELDS:
            self.assertEqual(getattr(product, name), self.data[name].upper())
        product.name = 'aço com proteção'
        product.save(update_fields=['name'])
        product.refresh_from_db()
        self.assertEqual(product.name, 'AÇO COM PROTEÇÃO')
