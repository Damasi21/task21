from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.configurations.models import Competitor
from apps.tasks.models import Task
from apps.proposals.models import Proposal
from .models import Opportunity, NegotiationCompetitor


class NegotiationCompetitorTests(TestCase):
    def setUp(self):
        self.company=Company.objects.create(name='Empresa')
        self.other=Company.objects.create(name='Outra')
        self.client.force_login(get_user_model().objects.create_superuser(username='neg-competitors',password='test'))
        session=self.client.session
        session['selected_company_id']=self.company.pk
        session.save()
        self.customer=Customer.objects.create(company=self.company,name='Cliente')
        self.item=Opportunity.objects.create(company=self.company,customer=self.customer,title='Negociação')
        self.foreign_customer=Customer.objects.create(company=self.other,name='Privado')
        self.foreign_item=Opportunity.objects.create(company=self.other,customer=self.foreign_customer,title='Privada')
        self.competitor=Competitor.objects.create(company=self.company,name='Concorrente A')
        self.second=Competitor.objects.create(company=self.company,name='Concorrente B')
        self.foreign=Competitor.objects.create(company=self.other,name='Concorrente privado')
        self.detail=reverse('opportunities:detail',args=[self.item.pk])
        self.url=reverse('opportunities:manage_competitor',args=[self.item.pk])

    def test_tabs_counters_default_and_inactive_records(self):
        Task.objects.create(company=self.company,customer=self.customer,opportunity=self.item,title='Ativa')
        Task.objects.create(company=self.company,customer=self.customer,opportunity=self.item,title='Inativa',is_active=False)
        Proposal.objects.create(company=self.company,customer=self.customer,opportunity=self.item,code='P1',title='Proposta')
        NegotiationCompetitor.objects.create(company=self.company,opportunity=self.item,competitor=self.competitor)
        response=self.client.get(self.detail)
        self.assertEqual(response.context['selected_tab'],'tasks')
        self.assertEqual(response.context['tab_counts'],{'tasks':1,'proposals':1,'competitors':1})
        for panel in ['tasks','proposals','competitors']:
            self.assertContains(response,'id="negotiation-panel-'+panel+'"')
        self.assertEqual(self.client.get(self.detail,{'tab':'competitors'}).context['selected_tab'],'competitors')
        self.assertEqual(self.client.get(self.detail,{'tab':'invalid'}).context['selected_tab'],'tasks')
        self.assertNotContains(response,'Concorrente privado')

    def test_add_multiple_duplicate_validation_update_remove_and_reactivate(self):
        for competitor in [self.competitor,self.second]:
            self.assertRedirects(self.client.post(self.url,{'action':'add','competitor':competitor.pk,'notes':'Observação'}),self.detail+'?tab=competitors')
        self.assertEqual(NegotiationCompetitor.objects.filter(is_active=True).count(),2)
        response=self.client.post(self.url,{'action':'add','competitor':self.competitor.pk})
        self.assertContains(response,'já está vinculado')
        self.assertEqual(response.context['selected_tab'],'competitors')
        link=NegotiationCompetitor.objects.get(competitor=self.competitor)
        self.client.post(self.url,{'action':'update','link_id':link.pk,'notes':'Condição comercial identificada'})
        link.refresh_from_db()
        self.assertEqual(link.notes,'Condição comercial identificada')
        self.client.post(self.url,{'action':'remove','link_id':link.pk})
        link.refresh_from_db()
        self.assertFalse(link.is_active)
        self.assertTrue(Competitor.objects.get(pk=self.competitor.pk).is_active)
        self.client.post(self.url,{'action':'add','competitor':self.competitor.pk,'notes':'Novo acompanhamento'})
        link.refresh_from_db()
        self.assertTrue(link.is_active)
        self.assertEqual(NegotiationCompetitor.objects.count(),2)
        self.assertEqual(link.notes,'Novo acompanhamento')

    def test_foreign_and_inactive_competitors_and_links_are_rejected(self):
        inactive=Competitor.objects.create(company=self.company,name='Inativo',is_active=False)
        for competitor in [self.foreign,inactive]:
            response=self.client.post(self.url,{'action':'add','competitor':competitor.pk})
            self.assertEqual(response.status_code,200)
            self.assertFalse(NegotiationCompetitor.objects.exists())
        foreign_link=NegotiationCompetitor.objects.create(company=self.other,opportunity=self.foreign_item,competitor=self.foreign,notes='Privado')
        for action in ['update','remove']:
            self.assertEqual(self.client.post(self.url,{'action':action,'link_id':foreign_link.pk,'notes':'Alterar'}).status_code,404)
        self.assertEqual(self.client.post(reverse('opportunities:manage_competitor',args=[self.foreign_item.pk]),{'action':'add','competitor':self.competitor.pk}).status_code,404)
        foreign_link.refresh_from_db()
        self.assertEqual(foreign_link.notes,'Privado')
        self.assertTrue(foreign_link.is_active)
        self.assertEqual(self.client.get(self.url).status_code,405)

    def test_notes_validation_and_preservation_of_inactive_catalog_link(self):
        link=NegotiationCompetitor.objects.create(company=self.company,opportunity=self.item,competitor=self.competitor,notes='Original')
        response=self.client.post(self.url,{'action':'update','link_id':link.pk,'notes':'x'*5001})
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.context['notes_form'].errors)
        link.refresh_from_db()
        self.assertEqual(link.notes,'Original')
        self.competitor.is_active=False
        self.competitor.save(update_fields=['is_active'])
        response=self.client.get(self.detail)
        self.assertEqual(response.context['tab_counts']['competitors'],1)
        self.assertContains(response,'Inativo no cadastro')
