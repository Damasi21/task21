from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.projects.models import Project, ProjectParticipant
from apps.projects.forms import ParticipantForm
from .models import ProjectRole


class ProjectRoleTests(TestCase):
    def setUp(self):
        self.company=Company.objects.create(name='Empresa')
        self.other=Company.objects.create(name='Outra')
        self.client.force_login(get_user_model().objects.create_superuser(username='roles-test',password='test'))
        session=self.client.session
        session['selected_company_id']=self.company.pk
        session.save()
        self.url=reverse('configurations:project_roles')

    def test_navigation_crud_and_isolation(self):
        self.assertContains(self.client.get(reverse('configurations:home')),reverse('configurations:projects'))
        self.assertContains(self.client.get(reverse('configurations:projects')),self.url)
        self.assertEqual(self.client.post(self.url,{'action':'add','name':'Contratante'}).status_code,302)
        role=ProjectRole.objects.get()
        self.assertEqual(role.company_id,self.company.pk)
        self.assertContains(self.client.post(self.url,{'action':'add','name':'CONTRATANTE'}),'já está cadastrado')
        foreign=ProjectRole.objects.create(company=self.other,name='Privado')
        self.assertNotContains(self.client.get(self.url),'Privado')
        for action in ['update','delete']:
            self.assertEqual(self.client.post(self.url,{'action':action,'item_id':foreign.pk,'name':'Mudar'}).status_code,404)
        self.assertEqual(self.client.post(self.url,{'action':'update','item_id':role.pk,'name':'Executora'}).status_code,302)
        role.refresh_from_db()
        self.assertEqual(role.name,'Executora')
        self.assertEqual(self.client.post(self.url,{'action':'delete','item_id':role.pk}).status_code,302)
        role.refresh_from_db()
        self.assertFalse(role.is_active)

    def test_project_selection_and_historical_role_are_preserved(self):
        role=ProjectRole.objects.create(company=self.company,name='Contratante')
        ProjectRole.objects.create(company=self.other,name='Privado')
        customer=Customer.objects.create(company=self.company,name='Cliente')
        project=Project.objects.create(company=self.company,name='Obra')
        participant=ProjectParticipant.objects.create(project=project,customer=customer,role=role.name)
        role.name='Novo nome'
        role.save()
        form=ParticipantForm(instance=participant,company=self.company)
        choices=dict(form.fields['role'].choices)
        self.assertIn('Contratante',choices)
        self.assertIn('Novo nome',choices)
        self.assertNotIn('Privado',choices)
        participant.refresh_from_db()
        self.assertEqual(participant.role,'Contratante')
        form=ParticipantForm({'customer':customer.pk,'role':'Privado'},company=self.company)
        self.assertFalse(form.is_valid())
        self.assertIn('role',form.errors)
