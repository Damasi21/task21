from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.proposals.models import Proposal
from apps.proposals.forms import ProposalForm
from apps.proposals.numbering import allocate_proposal_number
from .models import PaymentCondition, ProposalSettings


class ProposalSettingsTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Empresa')
        self.other = Company.objects.create(name='Outra')
        self.customer = Customer.objects.create(company=self.company, name='Cliente')
        self.client.force_login(get_user_model().objects.create_superuser(username='settings-proposal', password='test'))
        session = self.client.session
        session['selected_company_id'] = self.company.pk
        session.save()
        self.url = reverse('configurations:proposals')

    def test_sequence_advances_skips_existing_numbers_and_stays_per_company(self):
        Proposal.objects.create(company=self.company, customer=self.customer, code='000010', title='Anterior')
        self.assertEqual(allocate_proposal_number(self.company), '000011')
        self.assertEqual(allocate_proposal_number(self.company), '000012')
        self.assertEqual(allocate_proposal_number(self.other), '000001')
        self.assertEqual(self.client.post(self.url, {'action':'sequence','next_number':'100'}).status_code, 302)
        self.assertEqual(allocate_proposal_number(self.company), '000100')
        response = self.client.post(self.url, {'action':'sequence','next_number':'10'})
        self.assertContains(response, 'Informe um número maior')
        self.assertEqual(ProposalSettings.objects.get(company=self.company).next_number, 101)
        self.assertTrue(Proposal.objects.filter(code='000010').exists())
        self.assertContains(self.client.get(reverse('configurations:home')), self.url)

    def test_conditions_add_edit_delete_and_company_isolation(self):
        self.assertEqual(self.client.post(self.url, {'action':'add','name':'À vista'}).status_code, 302)
        condition = PaymentCondition.objects.get()
        self.assertEqual(condition.company_id, self.company.pk)
        self.assertContains(self.client.post(self.url, {'action':'add','name':'À VISTA'}), 'já está cadastrada')
        self.assertEqual(self.client.post(self.url, {'action':'update','item_id':condition.pk,'name':'30 dias'}).status_code, 302)
        condition.refresh_from_db()
        self.assertEqual(condition.name, '30 dias')
        foreign = PaymentCondition.objects.create(company=self.other, name='Privado')
        self.assertNotContains(self.client.get(self.url), 'Privado')
        for action in ['update','delete']:
            self.assertEqual(self.client.post(self.url, {'action':action,'item_id':foreign.pk,'name':'Alterado'}).status_code, 404)
        self.assertEqual(self.client.post(self.url, {'action':'delete','item_id':condition.pk}).status_code, 302)
        condition.refresh_from_db()
        self.assertFalse(condition.is_active)
        self.assertTrue(PaymentCondition.objects.get(pk=foreign.pk).is_active)

    def test_dropdown_uses_company_conditions_and_preserves_historical_text(self):
        PaymentCondition.objects.create(company=self.company, name='30 dias')
        PaymentCondition.objects.create(company=self.other, name='Privado')
        proposal = Proposal.objects.create(company=self.company, customer=self.customer, code='LEGACY', title='Anterior', payment_terms='60 dias antigo')
        form = ProposalForm(instance=proposal, company=self.company)
        values = dict(form.fields['payment_terms'].choices)
        self.assertIn('30 dias', values)
        self.assertIn('60 dias antigo', values)
        self.assertNotIn('Privado', values)
        form = ProposalForm({'customer':self.customer.pk,'payment_terms':'Privado','status':'draft','discount':'0','freight_amount':'0'}, instance=Proposal(company=self.company), company=self.company)
        self.assertFalse(form.is_valid())
        self.assertIn('payment_terms', form.errors)


from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from django.db import connection, close_old_connections
from django.test import TransactionTestCase


@skipUnless(connection.vendor == 'postgresql', 'Concurrent numbering is verified on PostgreSQL')
class ConcurrentProposalNumberingTests(TransactionTestCase):
    def test_concurrent_requests_get_distinct_numbers(self):
        company = Company.objects.create(name='Concorrência')
        def allocate(_):
            close_old_connections()
            try:
                return allocate_proposal_number(company)
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=4) as executor:
            codes = list(executor.map(allocate, range(4)))
        self.assertEqual(sorted(codes), ['000001','000002','000003','000004'])
        self.assertEqual(ProposalSettings.objects.get(company=company).next_number, 5)
