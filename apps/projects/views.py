from decimal import Decimal
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.utils import timezone
from django.template.loader import render_to_string
from apps.companies.utils import get_selected_company, require_selected_company
from apps.opportunities.models import Opportunity
from apps.proposals.models import Proposal
from apps.tasks.models import Task
from apps.configurations.models import ProjectStage
from .models import Project, ProjectParticipant
from .forms import ProjectForm, ParticipantFormSet, ParticipantForm, ProjectNotesForm, ActivityInlineForm


@require_selected_company
def project_list(request):
    company = get_selected_company(request)
    items = Project.objects.filter(company=company,is_active=True).select_related('responsible')
    query = request.GET.get('q','').strip()
    if query:
        items = items.filter(Q(name__icontains=query) | Q(description__icontains=query))
    return render(request,'projects/list.html',{'page_obj':Paginator(items,30).get_page(request.GET.get('page')),'query':query})


@require_selected_company
def project_form(request, pk=None):
    company = get_selected_company(request)
    with transaction.atomic():
        project = get_object_or_404(Project.objects.select_for_update(),company=company,is_active=True,pk=pk) if pk else Project(company=company)
        data = request.POST if request.method == 'POST' else None
        form = ProjectForm(data,instance=project,company=company,user=request.user)
        participants = ParticipantFormSet(data,instance=project,prefix='participants',form_kwargs={'company':company})
        if data is not None:
            valid_form, valid_participants = form.is_valid(), participants.is_valid()
            if valid_form and valid_participants:
                project = form.save()
                participants.instance = project
                participants.save()
                if project.main_customer_id:
                    ProjectParticipant.objects.get_or_create(project=project,customer=project.main_customer)
                messages.success(request,'Projeto salvo com sucesso')
                return redirect('projects:detail',pk=project.pk)
        return render(request,'projects/form.html',{'project':project,'form':form,'participants':participants})


@require_selected_company
def project_detail(request, pk):
    company = get_selected_company(request)
    project = get_object_or_404(Project.objects.select_related('responsible','main_customer'),company=company,is_active=True,pk=pk)
    negotiations = Opportunity.objects.filter(company=company,is_active=True,project=project,customer__company=company).select_related('customer','kanban_column')
    related = Q(opportunity__project=project,opportunity__company=company) | Q(project=project,opportunity__isnull=True)
    proposals = Proposal.objects.filter(related,company=company,is_active=True,customer__company=company).select_related('customer','opportunity')
    tasks = Task.objects.filter(related,company=company,is_active=True).filter(Q(customer__isnull=True)|Q(customer__company=company)).select_related('customer','opportunity','assigned_to','project_stage')
    participants = project.participants.filter(customer__company=company).select_related('customer')
    metrics = {'participants':participants.count(),'negotiations':negotiations.count(),'proposals':proposals.count(),'proposal_total':proposals.aggregate(value=Sum('total'))['value'] or Decimal('0'),'tasks':tasks.count(),'done':tasks.filter(status=Task.Status.DONE).count()}
    task_rows=list(tasks)
    for task in task_rows:
        task.inline_form=ActivityInlineForm(instance=task,company=company,user=request.user)
    used={task.project_stage_id for task in task_rows if task.project_stage_id}
    stages=list(ProjectStage.objects.filter(company=company).filter(Q(is_active=True)|Q(pk__in=used)))
    board=[{'stage':stage,'tasks':[task for task in task_rows if task.project_stage_id==stage.pk]} for stage in stages]
    unassigned=[task for task in task_rows if not task.project_stage_id or task.project_stage_id not in {stage.pk for stage in stages}]
    if unassigned or not stages:
        board.append({'stage':None,'tasks':unassigned})
    return render(request,'projects/detail.html',{'project':project,'participants':participants,'negotiations':negotiations,'proposals':proposals,'tasks':task_rows,'metrics':metrics,'board':board,'notes_form':ProjectNotesForm(instance=project)})


@require_selected_company
def participant_form(request,pk,participant_id=None):
    company=get_selected_company(request)
    with transaction.atomic():
        project=get_object_or_404(Project.objects.select_for_update(),pk=pk,company=company,is_active=True)
        participant=get_object_or_404(ProjectParticipant,pk=participant_id,project=project,customer__company=company) if participant_id else ProjectParticipant(project=project)
        is_main=participant.pk and participant.customer_id==project.main_customer_id
        form=ParticipantForm(request.POST if request.method=='POST' else None,instance=participant,company=company,prefix='participant')
        if request.method=='POST' and form.is_valid():
            duplicate=project.participants.filter(customer=form.cleaned_data['customer']).exclude(pk=participant.pk)
            if is_main and form.cleaned_data['customer'].pk!=project.main_customer_id:
                form.add_error('customer','Altere a empresa principal no cadastro do projeto antes de trocar este envolvido.')
            elif not participant.pk and project.participants.count() >= 100:
                form.add_error(None,'Este projeto já possui 100 envolvidos.')
            elif duplicate.exists():
                form.add_error('customer','Este cliente já está envolvido no projeto.')
            else:
                form.save()
                messages.success(request,'Envolvido salvo com sucesso')
                return redirect(reverse('projects:detail',args=[pk])+'#project-participants')
        return render(request,'projects/participant_form.html',{'form':form,'project':project,'participant':participant})


@require_selected_company
@require_POST
def participant_delete(request,pk,participant_id):
    company=get_selected_company(request)
    with transaction.atomic():
        project=get_object_or_404(Project.objects.select_for_update(),pk=pk,company=company,is_active=True)
        participant=get_object_or_404(ProjectParticipant,pk=participant_id,project=project,customer__company=company)
        if participant.customer_id==project.main_customer_id:
            messages.warning(request,'Altere a empresa principal do projeto antes de excluir este envolvido.')
            return redirect(reverse('projects:detail',args=[pk])+'#project-participants')
        participant.delete()
    messages.success(request,'Envolvido removido do projeto. O cadastro do cliente foi mantido.')
    return redirect(reverse('projects:detail',args=[pk])+'#project-participants')


@require_selected_company
@require_POST
def project_notes(request,pk):
    company=get_selected_company(request)
    with transaction.atomic():
        project=get_object_or_404(Project.objects.select_for_update(),pk=pk,company=company,is_active=True)
        form=ProjectNotesForm(request.POST,instance=project)
        if form.is_valid():
            form.save()
            messages.success(request,'Observações salvas com sucesso')
        else:
            messages.warning(request,'Não foi possível salvar as observações. Confira o texto.')
    return redirect(reverse('projects:detail',args=[pk])+'#project-notes')


@require_selected_company
@require_POST
def activity_update(request,pk,task_id):
    company=get_selected_company(request)
    with transaction.atomic():
        project=get_object_or_404(Project,pk=pk,company=company,is_active=True)
        related=Q(project=project,opportunity__isnull=True)|Q(opportunity__project=project,opportunity__company=company)
        task=get_object_or_404(Task.objects.select_for_update(of=('self',)).filter(related).filter(Q(customer__isnull=True)|Q(customer__company=company)),pk=task_id,company=company,is_active=True)
        form=ActivityInlineForm(request.POST,instance=task,company=company,user=request.user)
        if not form.is_valid():
            return JsonResponse({'errors':form.errors},status=400)
        # Limit this operation to the four editable fields, preserving task results and links.
        form.save(commit=False)
        task.save(update_fields=['assigned_to','priority','planned_start_date','due_at','updated_at'])
        return JsonResponse({'timeline':render_to_string('projects/activity_timeline.html',{'task':task}),'responsible':str(task.assigned_to) if task.assigned_to else 'Não informado','due':timezone.localtime(task.due_at).strftime('%d/%m/%Y %H:%M') if task.due_at else '—'})
