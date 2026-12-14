from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from .models import Competitor


class CompetitorTests(TestCase):
    def setUp(self):
        self.company=Company.objects.create(name='Empresa')
        self.other=Company.objects.create(name='Outra')
        self.client.force_login(get_user_model().objects.create_superuser(username='competitor-test',password='test'))
        session=self.client.session
        session['selected_company_id']=self.company.pk
        session.save()
        self.url=reverse('configurations:competitors')

    def test_navigation_and_crud(self):
        self.assertContains(self.client.get(reverse('configurations:home')),reverse('configurations:negotiations'))
        self.assertContains(self.client.get(reverse('configurations:negotiations')),self.url)
        self.assertRedirects(self.client.post(self.url,{'action':'add','name':'Concorrente A'}),self.url)
        item=Competitor.objects.get()
        self.assertEqual(item.company_id,self.company.pk)
        self.assertContains(self.client.get(self.url),'Concorrente A')
        self.assertRedirects(self.client.post(self.url,{'action':'update','item_id':item.pk,'name':'Concorrente B'}),self.url)
        item.refresh_from_db()
        self.assertEqual(item.name,'Concorrente B')
        self.assertRedirects(self.client.post(self.url,{'action':'delete','item_id':item.pk}),self.url)
        item.refresh_from_db()
        self.assertFalse(item.is_active)
        self.assertNotContains(self.client.get(self.url),'Concorrente B')

    def test_validation_duplicates_and_company_isolation(self):
        own=Competitor.objects.create(company=self.company,name='Concorrente')
        foreign=Competitor.objects.create(company=self.other,name='Privado')
        self.assertNotContains(self.client.get(self.url),'Privado')
        self.assertContains(self.client.post(self.url,{'action':'add','name':'CONCORRENTE'}),'já está cadastrado')
        self.assertEqual(self.client.post(self.url,{'action':'add','name':'   '}).status_code,200)
        self.assertEqual(self.client.post(self.url,{'action':'add','name':'x'*181}).status_code,200)
        for action in ['update','delete']:
            self.assertEqual(self.client.post(self.url,{'action':action,'item_id':foreign.pk,'name':'Alterado'}).status_code,404)
        self.assertEqual(Competitor.objects.count(),2)
        foreign.refresh_from_db()
        self.assertTrue(foreign.is_active)
        self.assertEqual(foreign.name,'Privado')
