from decimal import Decimal
from django.db.models import Q, Prefetch, F
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from django.urls import reverse
from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.http import require_POST
from apps.companies.utils import get_selected_company, require_selected_company
from apps.configurations.models import KanbanColumn, Salesperson
from apps.contacts.models import Contact
from apps.customers.models import Customer
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from apps.tasks.models import Task
from apps.proposals.models import Proposal
from .forms import NegotiationForm, NegotiationTaskForm
from .models import Opportunity


def negotiations(company):
    return Opportunity.objects.filter(company=company, is_active=True, customer__company=company).select_related(
        "customer", "customer__salesperson", "customer__group", "owner", "kanban_column").prefetch_related(
        Prefetch("tasks", queryset=Task.objects.filter(company=company, is_active=True, customer_id=F("opportunity__customer_id")), to_attr="negotiation_tasks"),
        Prefetch("proposals", queryset=Proposal.objects.filter(company=company, is_active=True, customer_id=F("opportunity__customer_id"), status__in=["draft", "sent"]).filter(Q(valid_until__isnull=True) | Q(valid_until__gte=timezone.localdate())), to_attr="current_proposals"),
        Prefetch("customer__contacts", queryset=Contact.objects.filter(company=company, is_active=True).order_by("-is_primary", "name"), to_attr="negotiation_contacts"))


@require_selected_company
def negotiation_list(request):
    company = get_selected_company(request)
    items = negotiations(company)
    query = request.GET.get("q", "").strip()
    if query:
        search = Q(title__icontains=query) | Q(customer__suggested_name__icontains=query) | Q(customer__name__icontains=query)
        if query.isdecimal():
            search |= Q(pk=int(query))
        items = items.filter(search)
    return render(request, "opportunities/list.html", {"negotiations": items, "query": query})


@require_selected_company
def negotiation_form(request, pk=None):
    company = get_selected_company(request)
    item = get_object_or_404(negotiations(company), pk=pk) if pk else Opportunity(company=company, owner=request.user)
    initial = {}
    if not pk and request.GET.get('project','').isdigit():
        initial['project'] = request.GET['project']
    form = NegotiationForm(request.POST if request.method == "POST" else None, instance=item, company=company, initial=initial)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, "Salvo com sucesso")
        if request.POST.get("action") == "schedule_next":
            return redirect("opportunities:task_create", pk=item.pk)
        return redirect("opportunities:detail", pk=item.pk)
    selected_id = str(form["customer"].value() or "")
    selected = form.fields["customer"].queryset.filter(pk=selected_id).first() if selected_id.isdecimal() else None
    return render(request, "opportunities/form.html", {"form": form, "negotiation": item,
        "selected_customer_name": (selected.suggested_name or selected.name) if selected else ""})


@require_selected_company
def customer_search(request):
    customers = Customer.objects.filter(company=get_selected_company(request), is_active=True).order_by("suggested_name", "name", "pk")
    query = request.GET.get("q", "").strip()
    if query:
        customers = customers.filter(Q(suggested_name__icontains=query) | Q(name__icontains=query) | Q(trading_name__icontains=query) | Q(tax_id__icontains=query))
    page = Paginator(customers, 30).get_page(request.GET.get("page", 1))
    return JsonResponse({"customers": [{"id": item.pk, "name": item.suggested_name or item.name,
        "trading_name": item.trading_name, "tax_id": item.tax_id} for item in page],
        "page": page.number, "pages": page.paginator.num_pages, "total": page.paginator.count,
        "has_next": page.has_next(), "has_previous": page.has_previous()})


@require_selected_company
def negotiation_detail(request, pk):
    company = get_selected_company(request)
    item = get_object_or_404(negotiations(company), pk=pk)
    proposal = Proposal.objects.filter(company=company, opportunity=item, customer=item.customer).first()
    available = Proposal.objects.filter(company=company, customer=item.customer, opportunity__isnull=True, is_active=True).filter(Q(project__isnull=True)|Q(project_id=item.project_id))
    return render(request, "opportunities/detail.html", {"negotiation": item, "proposal": proposal, "available_proposals": available})


@require_selected_company
def task_form(request, pk, task_id=None):
    company = get_selected_company(request)
    item = get_object_or_404(negotiations(company), pk=pk)
    task = get_object_or_404(Task, pk=task_id, company=company, opportunity=item, customer=item.customer, is_active=True) if task_id else Task(company=company, customer=item.customer, opportunity=item)
    form = NegotiationTaskForm(request.POST if request.method == "POST" else None, instance=task, company=company, user=request.user)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.company = company
        task.customer = item.customer
        task.opportunity = item
        task.save()
        messages.success(request, "Salvo com sucesso")
        if request.POST.get("action") == "schedule_next":
            return redirect("opportunities:task_create", pk=item.pk)
        return redirect("opportunities:detail", pk=item.pk)
    return render(request, "tasks/form.html", {"form": form, "task": task, "negotiation": item, "back": reverse("opportunities:detail", args=[item.pk])})


@require_selected_company
@require_POST
def link_proposal(request, pk):
    company = get_selected_company(request)
    item = get_object_or_404(Opportunity, company=company, pk=pk, customer__company=company, is_active=True)
    proposal_id = request.POST.get("proposal", "")
    if not proposal_id.isdecimal():
        messages.warning(request, "Selecione uma proposta do cliente.")
        return redirect("opportunities:detail", pk=pk)
    proposal = get_object_or_404(Proposal, pk=proposal_id, company=company, customer=item.customer, opportunity__isnull=True, is_active=True)
    try:
        with transaction.atomic():
            item = Opportunity.objects.select_for_update().get(pk=item.pk)
            if Proposal.objects.filter(opportunity=item).exists():
                messages.warning(request, "Esta negociação já possui uma proposta vinculada.")
            elif Proposal.objects.filter(pk=proposal.pk, opportunity__isnull=True).filter(Q(project__isnull=True)|Q(project_id=item.project_id)).update(opportunity=item, project=None):
                messages.success(request, "Salvo com sucesso")
            else:
                messages.warning(request, "A proposta já foi vinculada a outra negociação ou pertence a outro projeto.")
    except IntegrityError:
        messages.warning(request, "Esta negociação já possui uma proposta vinculada.")
    return redirect("opportunities:detail", pk=pk)


@require_selected_company
@require_POST
def task_complete(request, pk, task_id):
    company = get_selected_company(request)
    item = get_object_or_404(Opportunity, pk=pk, company=company, is_active=True, customer__company=company)
    task = get_object_or_404(Task, pk=task_id, company=company, opportunity=item, customer=item.customer, is_active=True)
    if task.status in (Task.Status.TODO, Task.Status.IN_PROGRESS, Task.Status.PENDING):
        task.status = Task.Status.DONE
        task.completed_at = timezone.now()
        task.save(update_fields=["status", "completed_at", "updated_at"])
    return redirect("opportunities:detail", pk=item.pk)


@require_selected_company
def kanban(request):
    company = get_selected_company(request)
    columns = list(KanbanColumn.objects.filter(company=company, is_active=True))
    active_ids = [column.pk for column in columns]
    base = Opportunity.objects.filter(company=company, is_active=True, customer__company=company)
    filters = {name: request.GET.get(name, "").strip() for name in ("q", "salesperson", "segment", "column")}
    opportunities = negotiations(company)
    if filters["q"]:
        search = Q(title__icontains=filters["q"]) | Q(customer__suggested_name__icontains=filters["q"]) | Q(customer__name__icontains=filters["q"]) | Q(customer__trading_name__icontains=filters["q"])
        if filters["q"].isdecimal():
            search |= Q(pk=int(filters["q"]))
        opportunities = opportunities.filter(search)
    if filters["salesperson"]:
        if filters["salesperson"].isdecimal():
            opportunities = opportunities.filter(customer__salesperson_id=filters["salesperson"], customer__salesperson__company=company)
        elif filters["salesperson"] == "__empty__":
            opportunities = opportunities.filter(customer__salesperson__isnull=True)
        else:
            opportunities = opportunities.none()
    if filters["segment"]:
        opportunities = opportunities.filter(customer__segment="" if filters["segment"] == "__empty__" else filters["segment"])
    if filters["column"]:
        if filters["column"] == "__empty__":
            opportunities = opportunities.exclude(kanban_column_id__in=active_ids)
        elif filters["column"].isdecimal() and int(filters["column"]) in active_ids:
            opportunities = opportunities.filter(kanban_column_id=filters["column"])
        else:
            opportunities = opportunities.none()
    cards = list(opportunities)
    buckets = {column.pk: [] for column in columns}
    unassigned = []
    for item in cards:
        if item.kanban_column_id in buckets:
            buckets[item.kanban_column_id].append(item)
        else:
            unassigned.append(item)
    board = [{"column": column, "cards": buckets[column.pk],
        "total": sum((item.amount for item in buckets[column.pk]), Decimal("0"))} for column in columns]
    return render(request, "opportunities/kanban.html", {"board": board, "columns": columns, "unassigned": unassigned,
        "filters": filters, "total_count": len(cards), "total_amount": sum((item.amount for item in cards), Decimal("0")),
        "salespeople": Salesperson.objects.filter(company=company, is_active=True),
        "segments": base.exclude(customer__segment="").order_by("customer__segment").values_list("customer__segment", flat=True).distinct()})


@require_selected_company
@require_POST
def move(request, opportunity_id):
    company = get_selected_company(request)
    item = get_object_or_404(Opportunity, pk=opportunity_id, company=company, customer__company=company, is_active=True)
    column_id = request.POST.get("column", "")
    if not column_id.isdecimal():
        return JsonResponse({"error": "Selecione uma etapa válida."}, status=400)
    column = get_object_or_404(KanbanColumn, pk=column_id, company=company, is_active=True)
    item.kanban_column = column
    item.save(update_fields=["kanban_column", "updated_at"])
    return JsonResponse({"ok": True})
