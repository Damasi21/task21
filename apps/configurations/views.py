from django.contrib import messages
from django.http import JsonResponse, Http404
from django.db import transaction
from django.db.models import Max, F
from django.shortcuts import redirect, render
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from django.urls import reverse
from apps.common.forms import normalize_registration_text

from apps.companies.utils import get_selected_company, require_selected_company
from apps.integrations.models import IntegrationConnection, OmieImportJob
from apps.integrations.omie import advance_job, job_payload

from .forms import OmieConfigurationForm, KanbanColumnForm, CompanyLogoForm, ProposalSequenceForm, PaymentConditionForm, ProjectRoleForm, CompetitorForm, ProjectStageForm
from .models import ProjectStage, Competitor, ProjectRole, ProposalSettings, PaymentCondition, CustomerGroup, CustomerSegment, CustomerStatus, CustomerTag, Salesperson, KanbanColumn


def _settings_cards(company):
    cards = [
        {
            "type": "group",
            "title": "Grupos",
            "icon": "/media/grupo.png",
            "items": CustomerGroup.objects.filter(company=company, is_active=True),
            "fields": ["name"],
            "url": reverse("configurations:manage", args=["group"]),
        },
        {
            "type": "status",
            "title": "Status",
            "icon": "/media/status.png",
            "items": CustomerStatus.objects.filter(company=company, is_active=True),
            "fields": ["name", "color"],
            "url": reverse("configurations:manage", args=["status"]),
        },
        {
            "type": "segment",
            "title": "Segmento",
            "icon": "/media/segmento.png",
            "items": CustomerSegment.objects.filter(company=company, is_active=True),
            "fields": ["name"],
            "url": reverse("configurations:manage", args=["segment"]),
        },
        {
            "type": "tag",
            "title": "Tags",
            "icon": "/media/tags.png",
            "items": CustomerTag.objects.filter(company=company, is_active=True),
            "fields": ["name", "color"],
            "url": reverse("configurations:manage", args=["tag"]),
        },
        {
            "type": "salesperson",
            "title": "Vendedor",
            "icon": "/media/vendedor.png",
            "items": Salesperson.objects.filter(company=company, is_active=True),
            "fields": ["name", "email", "phone"],
            "url": reverse("configurations:manage", args=["salesperson"]),
        },
    ]
    cards.append({
        "type": "kanban",
        "title": "Kan Ban",
        "icon": "/media/kanban.png",
        "subtitle": "Colunas e pontuação das etapas",
        "url": reverse("configurations:kanban"),
    })
    cards.append({'type':'negotiations','title':'Negociações','icon':'/media/negociacao.png','subtitle':'Cadastro de concorrentes','url':reverse('configurations:negotiations')})
    cards.append({'type':'projects','title':'Projetos','icon':'/media/projetos.png','subtitle':'Papéis dos envolvidos','url':reverse('configurations:projects')})
    cards.append({'type':'proposals', 'title':'Propostas', 'icon':'/media/propostas.png', 'subtitle':'Numeração e condições de pagamento', 'url':reverse('configurations:proposals')})
    cards.append({
        "type": "parameter",
        "title": "Parâmetro",
        "icon": "/media/parametro.png",
        "subtitle": "Parâmetros do sistema",
        "url": reverse("configurations:parameters"),
    })
    return cards


@require_selected_company
def home(request):
    moved = {'status','tag','segment','salesperson'}
    cards = [card for card in _settings_cards(get_selected_company(request)) if card['type'] not in moved]
    cards.insert(1, {'type':'registrations','title':'Cadastros','icon':'/media/cadastro.png','subtitle':'Status, tags, segmento e vendedor','url':reverse('configurations:registrations')})
    return render(request, 'configurations/home.html', {'cards':cards})


@require_selected_company
def registration_settings(request):
    all_cards = {card['type']:card for card in _settings_cards(get_selected_company(request))}
    cards = [all_cards[key] for key in ['status','tag','segment','salesperson']]
    return render(request,'configurations/home.html',{'cards':cards,'page_title':'Cadastros','back_url':reverse('configurations:home')})


@require_selected_company
def parameters(request):
    return render(request, 'configurations/parameters.html')


@require_selected_company
def company_logo(request):
    company = get_selected_company(request)
    form = CompanyLogoForm(request.POST if request.method == 'POST' else None, request.FILES or None, instance=company)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Imagem da empresa atualizada com sucesso')
        return redirect('configurations:company_logo')
    return render(request, "configurations/company_logo.html", {'logo_form': form})


@require_selected_company
def kanban(request):
    company = get_selected_company(request)
    columns = KanbanColumn.objects.filter(company=company, is_active=True)
    create_form = KanbanColumnForm(instance=KanbanColumn(company=company))
    edit_form = None
    edit_id = None
    if request.method == "POST":
        with transaction.atomic():
            # Serialize changes for each company, including the ten-column limit.
            # A no-op write also acquires the lock on SQLite.
            type(company).objects.filter(pk=company.pk).update(is_active=F("is_active"))
            action = request.POST.get("action")
            if action in ("update", "delete"):
                item_id = request.POST.get("item_id", "")
                if not item_id.isdecimal():
                    raise Http404
                item = get_object_or_404(columns, pk=item_id)
                if action == "delete":
                    item.is_active = False
                    item.save(update_fields=["is_active", "updated_at"])
                    return redirect("configurations:kanban")
                edit_id = item.pk
                edit_form = KanbanColumnForm(request.POST, instance=item)
                form = edit_form
            elif action == "create":
                create_form = KanbanColumnForm(request.POST, instance=KanbanColumn(company=company))
                form = create_form
            else:
                return redirect("configurations:kanban")
            valid = form.is_valid()
            if action == "create" and columns.count() >= 10:
                form.add_error(None, "O Kan Ban permite no máximo 10 colunas. Edite ou exclua uma coluna para adicionar outra.")
                valid = False
            if valid:
                item = form.save(commit=False)
                if action == "create":
                    item.position = (columns.aggregate(last=Max("position"))["last"] or 0) + 1
                item.save()
                messages.success(request, "Salvo com sucesso")
                return redirect("configurations:kanban")
    rows = []
    for item in columns:
        form = edit_form if item.pk == edit_id else KanbanColumnForm(instance=item)
        if item.pk != edit_id:
            for field in form.fields.values():
                field.widget.attrs["disabled"] = True
        rows.append({"item": item, "form": form, "editing": item.pk == edit_id})
    return render(request, "configurations/kanban.html", {"create_form": create_form, "rows": rows,
        "column_count": columns.count(), "limit_reached": columns.count() >= 10})


@require_selected_company
def omie(request):
    company = get_selected_company(request)
    connection = IntegrationConnection.objects.filter(company=company, provider="omie", is_active=True).first()
    credentials = connection.credentials if connection else {}
    form = OmieConfigurationForm(
        request.POST if request.method == "POST" else None,
        credentials=credentials,
        initial=connection.settings if connection else {},
    )
    if request.method == "POST" and form.is_valid():
        if connection is None:
            connection = IntegrationConnection(company=company, provider="omie", name="Integração OMIE",
                status=IntegrationConnection.Status.DISCONNECTED)
        connection.credentials = {
            **credentials,
            **{name: form.cleaned_data[name] for name in ("app_key", "app_secret") if form.cleaned_data[name]},
        }
        if request.POST.get("action") != "credentials":
            connection.settings = {
                **connection.settings,
                **{name: form.cleaned_data[name] for name in ("customers", "products", "services")},
            }
        connection.save()
        messages.success(request, "Salvo com sucesso")
        return redirect("configurations:omie")
    last_job = OmieImportJob.objects.filter(connection=connection).order_by("-pk").first() if connection else None
    return render(request, "configurations/omie.html", {"form": form,
        "credentials_ready": bool(credentials.get("app_key") and credentials.get("app_secret")),
        "import_job": job_payload(last_job) if last_job else None})


@require_selected_company
@require_POST
def omie_import_start(request):
    company = get_selected_company(request)
    connection = IntegrationConnection.objects.filter(company=company, provider="omie", is_active=True).first()
    if not connection or not all(connection.credentials.get(key) for key in ("app_key", "app_secret")):
        return JsonResponse({"error": "Salve App Key e App Secret antes de importar."}, status=400)
    entity = request.GET.get("entity", "customers")
    if entity not in ("customers", "products", "services"):
        return JsonResponse({"error": "Cadastro inválido."}, status=400)
    job, _ = OmieImportJob.objects.get_or_create(connection=connection, state="pending", defaults={"entity": entity})
    if job.entity != entity:
        return JsonResponse({"error": "Conclua a importação em andamento antes de iniciar outra."}, status=409)
    return JsonResponse(job_payload(job))


@require_selected_company
@require_POST
def omie_import_step(request, job_id):
    job = get_object_or_404(OmieImportJob.objects.select_related("connection", "connection__company"),
        pk=job_id, connection__company=get_selected_company(request), connection__is_active=True, connection__provider="omie")
    return JsonResponse(job_payload(advance_job(job)))


@require_selected_company
def manage(request, config_type):
    company = get_selected_company(request)
    config = _get_config(config_type)

    if not config:
        return redirect("configurations:home")

    if request.method == "POST":
        _handle_configuration_post(request, company)
        return redirect(reverse("configurations:manage", args=[config_type]))

    items = config["model"].objects.filter(company=company, is_active=True)
    return render(request, "configurations/manage.html", {"config": config, "items": items})


def _handle_configuration_post(request, company):
    config_type = request.POST.get("config_type")
    action = request.POST.get("action")
    model = _get_model(config_type)

    if not model:
        return

    if action == "delete":
        item = model.objects.filter(company=company, pk=request.POST.get("item_id")).first()
        if item:
            item.is_active = False
            item.save(update_fields=["is_active", "updated_at"])
        return

    name = normalize_registration_text((request.POST.get("name") or "").strip())

    if not name:
        return

    if action == "update":
        item = model.objects.filter(company=company, pk=request.POST.get("item_id")).first()
        if not item:
            return
    else:
        item = model(company=company)

    item.name = name

    if hasattr(item, "color"):
        item.color = request.POST.get("color") or "#D3AF37"
    if isinstance(item, Salesperson):
        item.email = (request.POST.get("email") or "").strip().lower()
        item.phone = (request.POST.get("phone") or "").strip()

    item.save()


def _get_model(config_type):
    config = _get_config(config_type)
    if not config:
        return None
    return config["model"]


def _get_config(config_type):
    return {
        "group": {
            "type": "group",
            "title": "Grupos",
            "singular": "grupo",
            "lucide_icon": "network",
            "model": CustomerGroup,
            "fields": ["name"],
        },
        "status": {
            "type": "status",
            "title": "Status",
            "singular": "status",
            "icon": "/media/status.png",
            "model": CustomerStatus,
            "fields": ["name", "color"],
        },
        "segment": {
            "type": "segment",
            "title": "Segmento",
            "singular": "segmento",
            "icon": "/media/segmento.png",
            "model": CustomerSegment,
            "fields": ["name"],
        },
        "tag": {
            "type": "tag",
            "title": "Tags",
            "singular": "tag",
            "icon": "/media/tags.png",
            "model": CustomerTag,
            "fields": ["name", "color"],
        },
        "salesperson": {
            "type": "salesperson",
            "title": "Vendedor",
            "singular": "vendedor",
            "icon": "/media/vendedor.png",
            "model": Salesperson,
            "fields": ["name", "email", "phone"],
        },
    }.get(config_type)


@require_selected_company
def proposal_settings(request):
    from apps.companies.models import Company
    from apps.proposals.numbering import minimum_next_number
    company = get_selected_company(request)
    with transaction.atomic():
        if request.method == 'POST':
            Company.objects.filter(pk=company.pk).update(is_active=F('is_active'))
        settings = ProposalSettings.objects.filter(company=company).first()
        next_number = max(settings.next_number if settings else 1, minimum_next_number(company))
        sequence_form = ProposalSequenceForm(initial={'next_number':next_number})
        condition_form = PaymentConditionForm()
        edit_id = None
        edit_form = None
        if request.method == 'POST':
            action = request.POST.get('action')
            success = False
            if action == 'sequence':
                sequence_form = ProposalSequenceForm(request.POST)
                if sequence_form.is_valid():
                    if sequence_form.cleaned_data['next_number'] < minimum_next_number(company):
                        sequence_form.add_error('next_number', 'Informe um número maior que os números já utilizados.')
                    else:
                        ProposalSettings.objects.update_or_create(company=company, defaults={'next_number':sequence_form.cleaned_data['next_number']})
                        success = True
            elif action in ['add', 'update', 'delete']:
                item = None
                if action != 'add':
                    item = get_object_or_404(PaymentCondition, company=company, is_active=True, pk=request.POST.get('item_id') if str(request.POST.get('item_id','')).isdecimal() else 0)
                if action == 'delete':
                    item.is_active = False
                    item.save(update_fields=['is_active','updated_at'])
                    success = True
                else:
                    bound = PaymentConditionForm(request.POST)
                    if action == 'add':
                        condition_form = bound
                    else:
                        edit_id, edit_form = item.pk, bound
                    if bound.is_valid():
                        duplicates = PaymentCondition.objects.filter(company=company, is_active=True, name__iexact=bound.cleaned_data['name'])
                        if item:
                            duplicates = duplicates.exclude(pk=item.pk)
                        if duplicates.exists():
                            bound.add_error('name', 'Esta condição de pagamento já está cadastrada.')
                        else:
                            item = item or PaymentCondition(company=company)
                            item.name = bound.cleaned_data['name']
                            item.save()
                            success = True
            if success:
                messages.success(request, 'Salvo com sucesso')
                return redirect('configurations:proposals')
        conditions = PaymentCondition.objects.filter(company=company, is_active=True)
        return render(request, 'configurations/proposals.html', {'sequence_form':sequence_form, 'condition_form':condition_form, 'conditions':conditions, 'edit_id':edit_id, 'edit_form':edit_form})


@require_selected_company
def project_settings(request):
    return render(request,'configurations/projects.html')


@require_selected_company
def project_roles(request):
    company=get_selected_company(request)
    form=ProjectRoleForm()
    edit_form=None
    edit_id=None
    if request.method == 'POST':
        with transaction.atomic():
            from apps.companies.models import Company
            Company.objects.filter(pk=company.pk).update(is_active=F('is_active'))
            action=request.POST.get('action')
            item=None
            if action in ['update','delete']:
                item=get_object_or_404(ProjectRole,company=company,is_active=True,pk=request.POST.get('item_id') if str(request.POST.get('item_id','')).isdecimal() else 0)
            if action == 'delete':
                item.is_active=False
                item.save(update_fields=['is_active','updated_at'])
                messages.success(request,'Papel excluído da lista; os projetos anteriores foram preservados.')
                return redirect('configurations:project_roles')
            if action in ['add','update']:
                bound=ProjectRoleForm(request.POST)
                if item:
                    edit_form,edit_id=bound,item.pk
                else:
                    form=bound
                if bound.is_valid():
                    matches=ProjectRole.objects.filter(company=company,is_active=True,name__iexact=bound.cleaned_data['name'])
                    if item:
                        matches=matches.exclude(pk=item.pk)
                    if matches.exists():
                        bound.add_error('name','Este papel já está cadastrado.')
                    else:
                        item=item or ProjectRole(company=company)
                        item.name=bound.cleaned_data['name']
                        item.save()
                        messages.success(request,'Salvo com sucesso')
                        return redirect('configurations:project_roles')
    return render(request,'configurations/project_roles.html',{'form':form,'roles':ProjectRole.objects.filter(company=company,is_active=True),'edit_form':edit_form,'edit_id':edit_id})


@require_selected_company
def negotiation_settings(request):
    return render(request,'configurations/negotiations.html')


@require_selected_company
def competitors(request):
    company=get_selected_company(request)
    form=CompetitorForm()
    edit_form=None
    edit_id=None
    if request.method == 'POST':
        with transaction.atomic():
            from apps.companies.models import Company
            Company.objects.filter(pk=company.pk).update(is_active=F('is_active'))
            action=request.POST.get('action')
            item=None
            if action in ['update','delete']:
                item=get_object_or_404(Competitor,company=company,is_active=True,pk=request.POST.get('item_id') if str(request.POST.get('item_id','')).isdecimal() else 0)
            if action == 'delete':
                item.is_active=False
                item.save(update_fields=['is_active','updated_at'])
                messages.success(request,'Concorrente excluído com sucesso.')
                return redirect('configurations:competitors')
            if action in ['add','update']:
                bound=CompetitorForm(request.POST)
                if item:
                    edit_form,edit_id=bound,item.pk
                else:
                    form=bound
                if bound.is_valid():
                    matches=Competitor.objects.filter(company=company,is_active=True,name__iexact=bound.cleaned_data['name'])
                    if item:
                        matches=matches.exclude(pk=item.pk)
                    if matches.exists():
                        bound.add_error('name','Este concorrente já está cadastrado.')
                    else:
                        item=item or Competitor(company=company)
                        item.name=bound.cleaned_data['name']
                        item.save()
                        messages.success(request,'Salvo com sucesso')
                        return redirect('configurations:competitors')
    return render(request,'configurations/competitors.html',{'form':form,'competitors':Competitor.objects.filter(company=company,is_active=True),'edit_form':edit_form,'edit_id':edit_id})


@require_selected_company
def project_stages(request):
    company=get_selected_company(request)
    form=ProjectStageForm()
    edit_form=None
    edit_id=None
    if request.method == 'POST':
        with transaction.atomic():
            from apps.companies.models import Company
            Company.objects.filter(pk=company.pk).update(is_active=F('is_active'))
            action=request.POST.get('action')
            item=None
            if action in ['update','delete']:
                item=get_object_or_404(ProjectStage,company=company,is_active=True,pk=request.POST.get('item_id') if str(request.POST.get('item_id','')).isdecimal() else 0)
            if action == 'delete':
                item.is_active=False
                item.save(update_fields=['is_active','updated_at'])
                messages.success(request,'Etapa desativada. As atividades existentes foram preservadas.')
                return redirect('configurations:project_stages')
            if action in ['add','update']:
                bound=ProjectStageForm(request.POST)
                if item:
                    edit_form,edit_id=bound,item.pk
                else:
                    form=bound
                if bound.is_valid():
                    matches=ProjectStage.objects.filter(company=company,is_active=True,name__iexact=bound.cleaned_data['name'])
                    if item:
                        matches=matches.exclude(pk=item.pk)
                    if matches.exists():
                        bound.add_error('name','Esta etapa já está cadastrada.')
                    else:
                        item=item or ProjectStage(company=company)
                        item.name=bound.cleaned_data['name']
                        item.position=bound.cleaned_data.get('position') or 0
                        item.save()
                        messages.success(request,'Salvo com sucesso')
                        return redirect('configurations:project_stages')
    return render(request,'configurations/project_stages.html',{'form':form,'stages':ProjectStage.objects.filter(company=company,is_active=True),'edit_form':edit_form,'edit_id':edit_id})
