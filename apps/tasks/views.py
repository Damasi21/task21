from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from apps.companies.utils import get_selected_company, require_selected_company
from .models import Task
from .forms import TaskForm

@require_selected_company
def workspace(request, pk=None):
    company = get_selected_company(request)
    items = Task.objects.filter(company=company, is_active=True).select_related("customer", "assigned_to")
    if pk is not None or request.resolver_match.url_name == "create":
        obj = get_object_or_404(items, pk=pk) if pk else Task(company=company)
        initial = {}
        if not pk and request.GET.get("customer", "").isdigit():
            initial["customer"] = request.GET["customer"]
        if not pk and request.GET.get("opportunity", "").isdigit():
            initial["opportunity"] = request.GET["opportunity"]
        form = TaskForm(request.POST or None, instance=obj, initial=initial, company=company, user=request.user)
        if request.method == "POST" and form.is_valid():
            saved = form.save()
            if request.POST.get("action") == "schedule_next":
                from urllib.parse import urlencode
                return redirect(reverse("tasks:create") + "?" + urlencode({"customer": saved.customer_id or "", "opportunity": saved.opportunity_id or ""}))
            return redirect("tasks:list")
        return render(request, "tasks/form.html", {"task": obj, "form": form, "back": reverse("tasks:list")})
    status = request.GET.get("status", "")
    if status in Task.Status.values:
        items = items.filter(status=status)
    if request.GET.get("mine") == "1":
        items = items.filter(assigned_to=request.user)
    query = request.GET.get("q", "").strip()
    if query:
        items = items.filter(Q(title__icontains=query) | Q(customer__name__icontains=query) | Q(assigned_to__username__icontains=query))
    page = Paginator(items, 30).get_page(request.GET.get("page"))
    rows = [{"name": x.title, "detail": f"{x.customer or 'Sem cliente'} · {x.get_status_display()} · {x.get_priority_display()} · {x.assigned_to or 'Sem responsável'}", "value": x.due_at, "url": reverse("tasks:update", args=[x.pk])} for x in page]
    return render(request, "workspace/list.html", {"title": "Central de tarefas", "rows": rows, "page_obj": page, "query": query, "create_url": reverse("tasks:create"), "task_filters": True, "status_choices": Task.Status.choices, "selected_status": status, "mine": request.GET.get("mine", "")})
