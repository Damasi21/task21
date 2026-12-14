from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.configurations.models import ProjectRole
from apps.opportunities.models import Opportunity
from apps.proposals.models import Proposal
from apps.proposals.forms import ProposalForm
from apps.tasks.models import Task
from apps.tasks.forms import TaskForm
from .models import Project, ProjectParticipant


class ProjectTests(TestCase):
    def setUp(self):
        self.company=Company.objects.create(name='Empresa')
        self.other=Company.objects.create(name='Outra')
        self.user=get_user_model().objects.create_superuser(username='project-test',password='test')
        self.client.force_login(self.user)
        session=self.client.session
        session['selected_company_id']=self.company.pk
        session.save()
        self.customer=Customer.objects.create(company=self.company,name='Construtora')
        self.second=Customer.objects.create(company=self.company,name='Aplicadora')
        self.foreign_customer=Customer.objects.create(company=self.other,name='Privado')
        self.project=Project.objects.create(company=self.company,name='Obra Aurora')
        self.foreign=Project.objects.create(company=self.other,name='Projeto privado')
        for name in ['Contratante','Executora','Depois']:
            ProjectRole.objects.create(company=self.company,name=name)
        self.url=reverse('projects:create')

    def data(self):
        return {'name':'Novo projeto','status':'planned','responsible':self.user.pk,'start_date':'2026-12-01','end_date':'2027-02-01','description':'Obra',
            'participants-TOTAL_FORMS':'2','participants-INITIAL_FORMS':'0','participants-0-customer':self.customer.pk,'participants-0-role':'Contratante','participants-1-customer':self.second.pk,'participants-1-role':'Executora'}

    def test_create_multiple_participants_dates_and_navigation(self):
        response=self.client.post(self.url,self.data())
        project=Project.objects.get(name='Novo projeto')
        self.assertRedirects(response,reverse('projects:detail',args=[project.pk]))
        self.assertEqual(project.company_id,self.company.pk)
        self.assertEqual(project.start_date,date(2026,12,1))
        self.assertEqual(set(project.customers.values_list('pk',flat=True)),{self.customer.pk,self.second.pk})
        self.assertContains(self.client.get(reverse('projects:detail',args=[project.pk])),'Contratante')
        self.assertContains(self.client.get(reverse('projects:list')),reverse('projects:detail',args=[project.pk]))
        self.assertNotContains(self.client.get(reverse('projects:list')),'Projeto privado')
        self.assertEqual(self.client.get(reverse('projects:detail',args=[self.foreign.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('projects:update',args=[self.foreign.pk]),self.data()).status_code,404)

    def test_invalid_dates_foreign_and_duplicate_participants_are_atomic(self):
        for changes in [{'end_date':'2026-11-01'},{'participants-0-customer':self.foreign_customer.pk},{'participants-1-customer':self.customer.pk}]:
            response=self.client.post(self.url,dict(self.data(),**changes))
            self.assertEqual(response.status_code,200)
            self.assertFalse(Project.objects.filter(name='Novo projeto').exists())
            self.assertFalse(ProjectParticipant.objects.exists())

    def test_scoped_edit_and_remove_participants(self):
        own=ProjectParticipant.objects.create(project=self.project,customer=self.customer,role='Antes')
        foreign=ProjectParticipant.objects.create(project=self.foreign,customer=self.foreign_customer)
        url=reverse('projects:update',args=[self.project.pk])
        data={'name':self.project.name,'status':'in_progress','participants-TOTAL_FORMS':'1','participants-INITIAL_FORMS':'1','participants-0-id':own.pk,'participants-0-customer':self.customer.pk,'participants-0-role':'Depois'}
        self.assertEqual(self.client.post(url,data).status_code,302)
        own.refresh_from_db()
        self.assertEqual(own.role,'Depois')
        self.assertEqual(self.client.post(url,dict(data,**{'participants-0-id':foreign.pk})).status_code,200)
        self.assertTrue(ProjectParticipant.objects.filter(pk=foreign.pk).exists())
        self.assertEqual(self.client.post(url,dict(data,**{'participants-0-DELETE':'on'})).status_code,302)
        self.assertFalse(ProjectParticipant.objects.filter(pk=own.pk).exists())

    def test_consolidation_counts_each_record_once_and_follows_negotiation(self):
        negotiation=Opportunity.objects.create(company=self.company,customer=self.customer,title='Venda',project=self.project)
        linked=Proposal.objects.create(company=self.company,customer=self.customer,opportunity=negotiation,code='LINK',title='Ligada',total=100)
        direct=Proposal.objects.create(company=self.company,customer=self.second,project=self.project,code='DIRECT',title='Direta',total=50)
        task=Task.objects.create(company=self.company,customer=self.customer,opportunity=negotiation,title='Contato',status='done')
        general=Task.objects.create(company=self.company,project=self.project,title='Visitar obra')
        Task.objects.create(company=self.other,project=self.project,title='Não exibir')
        response=self.client.get(reverse('projects:detail',args=[self.project.pk]))
        metrics=response.context['metrics']
        self.assertEqual((metrics['negotiations'],metrics['proposals'],metrics['tasks'],metrics['done']),(1,2,2,1))
        self.assertEqual(metrics['proposal_total'],Decimal('150'))
        self.assertNotContains(response,'Não exibir')
        new=Project.objects.create(company=self.company,name='Outro projeto')
        negotiation.project=new
        negotiation.save(update_fields=['project'])
        old=self.client.get(reverse('projects:detail',args=[self.project.pk]))
        new_response=self.client.get(reverse('projects:detail',args=[new.pk]))
        self.assertEqual((old.context['metrics']['proposals'],old.context['metrics']['tasks']),(1,1))
        self.assertEqual((new_response.context['metrics']['proposals'],new_response.context['metrics']['tasks']),(1,1))
        self.assertEqual(Proposal.objects.count(),2)
        self.assertEqual(Task.objects.filter(company=self.company).count(),2)

    def test_optional_negotiation_project_scopes_and_prefills(self):
        data={'title':'Venda','customer':self.customer.pk,'amount':'10','project':self.project.pk}
        self.assertEqual(self.client.post(reverse('opportunities:create'),data).status_code,302)
        item=Opportunity.objects.get(title='Venda')
        self.assertEqual(item.project_id,self.project.pk)
        self.assertContains(self.client.get(reverse('opportunities:detail',args=[item.pk])),reverse('projects:detail',args=[self.project.pk]))
        self.assertEqual(self.client.post(reverse('opportunities:create'),dict(data,title='Inválida',project=self.foreign.pk)).status_code,200)
        self.assertFalse(Opportunity.objects.filter(title='Inválida').exists())
        self.assertEqual(self.client.post(reverse('opportunities:create'),dict(data,title='Sem Projeto',project='')).status_code,302)
        response=self.client.get(reverse('opportunities:create'),{'project':self.project.pk})
        self.assertEqual(str(response.context['form']['project'].value()),str(self.project.pk))

    def test_project_tasks_and_proposals_forms_are_scoped(self):
        data={'title':'Visitar obra','assigned_to':self.user.pk,'project':self.project.pk}
        self.assertEqual(self.client.post(reverse('tasks:create'),data).status_code,302)
        task=Task.objects.get(title='Visitar Obra')
        self.assertEqual(task.project_id,self.project.pk)
        response=self.client.post(reverse('tasks:create'),dict(data,project=self.foreign.pk))
        self.assertEqual(response.status_code,200)
        self.assertEqual(Task.objects.count(),1)
        proposal=ProposalForm({'customer':self.customer.pk,'project':self.foreign.pk,'status':'draft','freight_amount':'0','discount':'0'},instance=Proposal(company=self.company),company=self.company)
        self.assertFalse(proposal.is_valid())
        self.assertIn('project',proposal.errors)
        negotiation=Opportunity.objects.create(company=self.company,customer=self.customer,title='Venda',project=self.project)
        form=TaskForm(dict(data,opportunity=negotiation.pk,project=''),instance=Task(company=self.company),company=self.company,user=self.user)
        self.assertTrue(form.is_valid(),form.errors)
        self.assertIsNone(form.cleaned_data['project'])

    def test_link_proposal_rejects_conflicting_project_and_removes_duplicate_association(self):
        negotiation=Opportunity.objects.create(company=self.company,customer=self.customer,title='Venda',project=self.project)
        other_project=Project.objects.create(company=self.company,name='Outro')
        proposal=Proposal.objects.create(company=self.company,customer=self.customer,project=other_project,code='ONE',title='Proposta')
        url=reverse('opportunities:link_proposal',args=[negotiation.pk])
        self.client.post(url,{'proposal':proposal.pk})
        proposal.refresh_from_db()
        self.assertIsNone(proposal.opportunity_id)
        proposal.project=self.project
        proposal.save(update_fields=['project'])
        self.client.post(url,{'proposal':proposal.pk})
        proposal.refresh_from_db()
        self.assertEqual(proposal.opportunity_id,negotiation.pk)
        self.assertIsNone(proposal.project_id)

    def test_logged_in_user_is_default_responsible_and_edit_preserves_assignment(self):
        response=self.client.get(reverse('projects:create'))
        self.assertEqual(response.context['form']['responsible'].value(),self.user.pk)
        response=self.client.get(reverse('tasks:create'))
        self.assertEqual(response.context['form']['assigned_to'].value(),self.user.pk)
        other_user=get_user_model().objects.create_user(username='other-responsible',password='test')
        self.project.responsible=other_user
        self.project.save(update_fields=['responsible'])
        response=self.client.get(reverse('projects:update',args=[self.project.pk]))
        self.assertEqual(response.context['form']['responsible'].value(),other_user.pk)

    def test_participant_customer_search_widget_and_validation_preserve_selected_client(self):
        response=self.client.get(self.url)
        self.assertContains(response,'Buscar cliente envolvido')
        self.assertContains(response,'type="hidden" name="participants-0-customer"')
        self.assertNotContains(response,'<select name="participants-0-customer"')
        response=self.client.post(self.url,dict(self.data(),end_date='2026-11-01'))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'value="Construtora"')
        self.assertContains(response,'value="Aplicadora"')
        participant=ProjectParticipant.objects.create(project=self.project,customer=self.customer,role='Contratante')
        self.assertContains(self.client.get(reverse('projects:update',args=[self.project.pk])),'value="Construtora"')

    def test_individual_participant_actions_and_customer_preservation(self):
        create=reverse('projects:participant_create',args=[self.project.pk])
        self.assertContains(self.client.get(create),'Buscar cliente envolvido')
        data={'participant-customer':self.customer.pk,'participant-role':'Contratante'}
        back=reverse('projects:detail',args=[self.project.pk])+'#project-participants'
        self.assertRedirects(self.client.post(create,data),back)
        participant=ProjectParticipant.objects.get(project=self.project)
        response=self.client.get(reverse('projects:detail',args=[self.project.pk]))
        edit=reverse('projects:participant_update',args=[self.project.pk,participant.pk])
        delete=reverse('projects:participant_delete',args=[self.project.pk,participant.pk])
        self.assertContains(response,edit)
        self.assertContains(response,delete)
        self.assertContains(response,'Incluir envolvido')
        self.assertContains(self.client.get(edit),'value="Construtora"')
        self.assertRedirects(self.client.post(edit,dict(data,**{'participant-role':'Executora'})),back)
        participant.refresh_from_db()
        self.assertEqual(participant.role,'Executora')
        self.assertEqual(self.client.get(delete).status_code,405)
        self.assertRedirects(self.client.post(delete),back)
        self.assertFalse(ProjectParticipant.objects.filter(pk=participant.pk).exists())
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk).exists())

    def test_individual_participant_rejects_duplicates_and_foreign_associations(self):
        create=reverse('projects:participant_create',args=[self.project.pk])
        ProjectParticipant.objects.create(project=self.project,customer=self.customer)
        response=self.client.post(create,{'participant-customer':self.customer.pk})
        self.assertContains(response,'já está envolvido')
        self.assertEqual(ProjectParticipant.objects.filter(project=self.project).count(),1)
        response=self.client.post(create,{'participant-customer':self.foreign_customer.pk})
        self.assertEqual(response.status_code,200)
        foreign=ProjectParticipant.objects.create(project=self.foreign,customer=self.foreign_customer)
        for action in ['participant_update','participant_delete']:
            url=reverse('projects:'+action,args=[self.project.pk,foreign.pk])
            self.assertEqual(self.client.post(url,{'participant-customer':self.second.pk}).status_code,404)
        self.assertEqual(self.client.get(reverse('projects:participant_create',args=[self.foreign.pk])).status_code,404)
        self.assertTrue(ProjectParticipant.objects.filter(pk=foreign.pk).exists())
