from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from apps.configurations.models import Salesperson, PaymentCondition
from apps.customers.models import Customer
from apps.products.models import Product
from apps.services.models import Service
from .models import Proposal, ProposalItem


class ProposalTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Empresa')
        self.other = Company.objects.create(name='Outra')
        self.client.force_login(get_user_model().objects.create_superuser(username='proposal-test', password='test'))
        session = self.client.session
        session['selected_company_id'] = self.company.pk
        session.save()
        seller = Salesperson.objects.create(company=self.company, name='Vendedor')
        self.customer = Customer.objects.create(company=self.company, name='Cliente', suggested_name='Nome Sugerido', salesperson=seller)
        self.foreign_customer = Customer.objects.create(company=self.other, name='Privado')
        self.product = Product.objects.create(company=self.company, name='Produto', unit_price='10.10')
        self.service = Service.objects.create(company=self.company, name='Serviço', base_price='20.25')
        self.foreign_product = Product.objects.create(company=self.other, name='Privado')
        PaymentCondition.objects.create(company=self.company, name='30 dias')
        self.create_url = reverse('proposals:create')

    def data(self):
        return {'customer':self.customer.pk, 'payment_terms':'30 dias', 'status':'draft', 'freight_amount':'5.50', 'discount':'1.00', 'notes':'Observação', 'additional_info':'Informações', 'freight_details':'Transportadora',
            'products-TOTAL_FORMS':'1', 'products-INITIAL_FORMS':'0', 'products-0-product':self.product.pk, 'products-0-description':'', 'products-0-quantity':'2', 'products-0-unit_price':'10.10',
            'services-TOTAL_FORMS':'1', 'services-INITIAL_FORMS':'0', 'services-0-service':self.service.pk, 'services-0-description':'', 'services-0-quantity':'1.50', 'services-0-unit_price':'20.25'}

    def test_create_mixed_proposal_recalculates_totals_and_preserves_fields(self):
        data = self.data()
        data['total'] = '9999'
        response = self.client.post(self.create_url, data)
        proposal = Proposal.objects.get()
        self.assertRedirects(response, reverse('proposals:update', args=[proposal.pk]))
        self.assertEqual(proposal.subtotal, Decimal('50.58'))
        self.assertEqual(proposal.total, Decimal('55.08'))
        self.assertEqual(proposal.payment_terms, '30 dias')
        self.assertEqual(proposal.code, '000001')
        self.assertEqual(proposal.items.count(), 2)
        self.assertEqual(proposal.items.get(product=self.product).total, Decimal('20.20'))
        self.assertEqual(proposal.items.get(service=self.service).total, Decimal('30.38'))
        self.assertTrue(all(i.company_id == self.company.pk for i in proposal.items.all()))
        self.assertContains(self.client.get(reverse('proposals:list')), proposal.code)
        response = self.client.get(reverse('proposals:update', args=[proposal.pk]))
        self.assertContains(response, 'Vendedor')
        self.assertContains(response, 'Informações adicionais')
        self.assertContains(response, 'Transportadora')

    def test_validation_is_atomic_and_rejects_foreign_customer_catalog_and_invalid_values(self):
        for change in [{'customer':self.foreign_customer.pk}, {'products-0-product':self.foreign_product.pk}, {'products-0-quantity':'0'}, {'services-0-unit_price':'-1'}, {'freight_amount':'-1'}, {'discount':'1000'}, {'products-TOTAL_FORMS':'201'}]:
            response = self.client.post(self.create_url, dict(self.data(), **change))
            self.assertEqual(response.status_code, 200)
            self.assertFalse(Proposal.objects.exists())
            self.assertFalse(ProposalItem.objects.exists())

    def test_update_delete_and_protect_existing_items(self):
        self.client.post(self.create_url, self.data())
        proposal = Proposal.objects.get()
        product_item = proposal.items.get(product=self.product)
        service_item = proposal.items.get(service=self.service)
        url = reverse('proposals:update', args=[proposal.pk])
        data = self.data()
        data.update({'products-INITIAL_FORMS':'1', 'services-INITIAL_FORMS':'1', 'products-0-id':product_item.pk, 'services-0-id':service_item.pk, 'products-0-quantity':'3', 'services-0-DELETE':'on'})
        self.assertEqual(self.client.post(url, data).status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.total, Decimal('34.80'))
        self.assertEqual(proposal.items.count(), 1)
        forged = dict(data, **{'products-INITIAL_FORMS':'0', 'services-INITIAL_FORMS':'0', 'services-TOTAL_FORMS':'0'})
        self.assertEqual(self.client.post(url, forged).status_code, 200)
        self.assertEqual(proposal.items.count(), 1)
        foreign = Proposal.objects.create(company=self.other, customer=self.foreign_customer, code='FOREIGN', title='Privada')
        foreign_item = ProposalItem.objects.create(company=self.other, proposal=foreign, description='Privado')
        forged = dict(data, **{'products-0-id':foreign_item.pk, 'services-INITIAL_FORMS':'0', 'services-TOTAL_FORMS':'0'})
        self.assertEqual(self.client.post(url, forged).status_code, 200)
        self.assertTrue(ProposalItem.objects.filter(pk=foreign_item.pk).exists())
        self.assertEqual(self.client.get(reverse('proposals:update', args=[foreign.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('proposals:update', args=[foreign.pk]), data).status_code, 404)

    def test_search_and_navigation(self):
        response = self.client.get(reverse('proposals:customer_search'), {'q':'Sugerido'})
        customer = response.json()['customers'][0]
        self.assertEqual(customer['id'], self.customer.pk)
        self.assertEqual(customer['seller'], 'Vendedor')
        self.assertEqual(self.client.get(reverse('proposals:customer_search'), {'q':'Privado'}).json()['customers'], [])
        self.assertContains(self.client.get(self.create_url), 'panel-products')
        self.assertContains(self.client.get(reverse('dashboard:home')), reverse('proposals:list'))
