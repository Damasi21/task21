from datetime import date, datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.companies.models import Company
from apps.customers.models import Customer
from apps.tasks.models import Task
from apps.configurations.models import ProjectStage
from .models import Project, ProjectParticipant


class ProjectBoardTests(TestCase):
    def setUp(self):
        self.company=Company.objects.create(name='Empresa')
        self.other=Company.objects.create(name='Outra')
        self.user=get_user_model().objects.create_superuser(username='board-project-test',password='test')
        self.client.force_login(self.user)
        session=self.client.session
        session['selected_company_id']=self.company.pk
        session.save()
        self.customer=Customer.objects.create(company=self.company,name='Principal')
        self.foreign_customer=Customer.objects.create(company=self.other,name='Privado')
        self.project=Project.objects.create(company=self.company,name='Obra',description='Texto anterior')
        self.stage=ProjectStage.objects.create(company=self.company,name='Planejamento',position=1)
        self.foreign_stage=ProjectStage.objects.create(company=self.other,name='Etapa privada')

    def test_main_customer_is_participant_and_old_notes_can_be_edited(self):
        data={'name':'Nova obra','status':'planned','main_customer':self.customer.pk,'participants-TOTAL_FORMS':'0','participants-INITIAL_FORMS':'0','description':'Observações salvas'}
        self.assertEqual(self.client.post(reverse('projects:create'),data).status_code,302)
        project=Project.objects.get(name='Nova obra')
        participant=project.participants.get()
        self.assertEqual(participant.customer_id,self.customer.pk)
        response=self.client.get(reverse('projects:detail',args=[project.pk]))
        self.assertContains(response,'Empresa principal')
        self.assertContains(response,'project-notes')
        self.assertContains(response,'Observações salvas')
        self.client.post(reverse('projects:participant_delete',args=[project.pk,participant.pk]))
        self.assertTrue(ProjectParticipant.objects.filter(pk=participant.pk).exists())
        another=Customer.objects.create(company=self.company,name='Outro envolvido')
        response=self.client.post(reverse('projects:participant_update',args=[project.pk,participant.pk]),{'participant-customer':another.pk,'participant-role':''})
        self.assertEqual(response.status_code,200)
        participant.refresh_from_db()
        self.assertEqual(participant.customer_id,self.customer.pk)
        self.assertEqual(self.client.post(reverse('projects:notes',args=[project.pk]),{'description':'Texto revisado'}).status_code,302)
        project.refresh_from_db()
        self.assertEqual(project.description,'Texto revisado')
        data.update(name='Inválido',main_customer=self.foreign_customer.pk)
        self.assertEqual(self.client.post(reverse('projects:create'),data).status_code,200)
        self.assertFalse(Project.objects.filter(name='Inválido').exists())

    def test_activity_reuses_task_and_validates_dates_stage_and_user(self):
        data={'title':'Planejar obra','project':self.project.pk,'project_stage':self.stage.pk,'assigned_to':self.user.pk,'planned_start_date':'2026-12-20','task_date':'2026-12-25','task_time':'12:00','priority':'high'}
        self.assertEqual(self.client.post(reverse('tasks:create'),data).status_code,302)
        task=Task.objects.get()
        self.assertEqual(task.project_stage_id,self.stage.pk)
        self.assertEqual(task.priority,'high')
        self.assertEqual(task.planned_start_date,date(2026,12,20))
        response=self.client.get(reverse('projects:detail',args=[self.project.pk]))
        lane=next(lane for lane in response.context['board'] if lane['stage']==self.stage)
        self.assertEqual([item.pk for item in lane['tasks']],[task.pk])
        self.assertEqual(response.context['metrics']['tasks'],1)
        for changes in [{'project_stage':self.foreign_stage.pk},{'planned_start_date':'2026-12-30'},{'project':''}]:
            self.assertEqual(self.client.post(reverse('tasks:create'),dict(data,**changes)).status_code,200)
            self.assertEqual(Task.objects.count(),1)
        self.stage.is_active=False
        self.stage.save(update_fields=['is_active'])
        self.assertContains(self.client.get(reverse('projects:detail',args=[self.project.pk])),'Planejamento')

    def test_timeline_colors_and_completion_precedence(self):
        now=datetime(2026,12,14,15,tzinfo=dt_timezone.utc)
        with timezone.override('America/Sao_Paulo'), patch('apps.tasks.models.timezone.now',return_value=now):
            cases=[('future',date(2026,12,15),now+timedelta(days=5)),('on-time',date(2026,12,10),now+timedelta(days=5)),('warning',date(2026,12,10),now+timedelta(days=2)),('late',date(2026,12,14),now-timedelta(hours=1)),('neutral',None,None)]
            for color,start,due in cases:
                with self.subTest(color=color):
                    task=Task(planned_start_date=start,due_at=due)
                    self.assertEqual(task.timeline['color'],color)
            task=Task(status='done',due_at=now-timedelta(days=2),completed_at=now)
            self.assertEqual(task.timeline['color'],'neutral')
            self.assertEqual(task.timeline['label'],'Concluída com atraso')
            task.completed_at=now-timedelta(days=3)
            self.assertEqual(task.timeline['label'],'Concluída no prazo')
            task=Task(planned_start_date=date(2026,12,14),due_at=now-timedelta(hours=1))
            self.assertEqual(task.timeline['elapsed'],100)

    def test_stage_settings_crud_and_scope(self):
        url=reverse('configurations:project_stages')
        self.assertContains(self.client.get(reverse('configurations:projects')),url)
        self.assertNotContains(self.client.get(url),'Etapa privada')
        self.assertEqual(self.client.post(url,{'action':'add','name':'Execução','position':'2'}).status_code,302)
        stage=ProjectStage.objects.get(name='Execução')
        self.assertEqual(stage.position,2)
        self.assertEqual(self.client.post(url,{'action':'update','item_id':stage.pk,'name':'Entrega','position':'3'}).status_code,302)
        stage.refresh_from_db()
        self.assertEqual((stage.name,stage.position),('Entrega',3))
        self.assertEqual(self.client.post(url,{'action':'delete','item_id':self.foreign_stage.pk}).status_code,404)
        self.client.post(url,{'action':'delete','item_id':stage.pk})
        stage.refresh_from_db()
        self.assertFalse(stage.is_active)


class ProjectActivityInlineTests(TestCase):
    setUp = ProjectBoardTests.setUp
    def test_inline_updates_only_allowed_fields_and_timeline(self):
        task=Task.objects.create(company=self.company,project=self.project,title='Atividade',description='Preservada',status='done',outcome='effective',assigned_to=self.user,completed_at=timezone.now())
        url=reverse('projects:activity_update',args=[self.project.pk,task.pk])
        data={'assigned_to':self.user.pk,'priority':'urgent','planned_start_date':'2026-12-10','due_at':'2026-12-20T14:30','title':'Tentativa','status':'todo','project': ''}
        response=self.client.post(url,data)
        self.assertEqual(response.status_code,200)
        self.assertIn('timeline',response.json())
        task.refresh_from_db()
        self.assertEqual(task.title,'Atividade')
        self.assertEqual(task.description,'Preservada')
        self.assertEqual(task.status,'done')
        self.assertEqual(task.outcome,'effective')
        self.assertEqual(task.priority,'urgent')
        self.assertEqual(task.planned_start_date,date(2026,12,10))
        self.assertEqual(timezone.localtime(task.due_at).hour,14)
        self.assertContains(self.client.get(reverse('projects:detail',args=[self.project.pk])),url)
        for change in [{'priority':'invalid'},{'planned_start_date':'2026-12-30'},{'assigned_to':get_user_model().objects.create_user(username='outside').pk}]:
            self.assertEqual(self.client.post(url,dict(data,**change)).status_code,400)
            task.refresh_from_db()
            self.assertEqual(task.priority,'urgent')
            self.assertEqual(task.planned_start_date,date(2026,12,10))
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertEqual(self.client.post(url,dict(data,planned_start_date='',due_at='')).status_code,200)
        task.refresh_from_db()
        self.assertIsNone(task.due_at)
        self.assertIsNone(task.planned_start_date)

    def test_inline_scopes_project_and_includes_negotiation_tasks(self):
        from apps.opportunities.models import Opportunity
        opportunity=Opportunity.objects.create(company=self.company,customer=self.customer,title='Negociação',project=self.project)
        task=Task.objects.create(company=self.company,opportunity=opportunity,title='Ligada à negociação')
        url=reverse('projects:activity_update',args=[self.project.pk,task.pk])
        data={'assigned_to':self.user.pk,'priority':'high','planned_start_date':'','due_at':''}
        self.assertEqual(self.client.post(url,data).status_code,200)
        other_project=Project.objects.create(company=self.company,name='Outro')
        self.assertEqual(self.client.post(reverse('projects:activity_update',args=[other_project.pk,task.pk]),data).status_code,404)
        foreign=Task.objects.create(company=self.other,project=self.project,title='Privada')
        self.assertEqual(self.client.post(reverse('projects:activity_update',args=[self.project.pk,foreign.pk]),data).status_code,404)
        task.refresh_from_db()
        self.assertIsNone(task.project_id)
        self.assertEqual(task.opportunity_id,opportunity.pk)
