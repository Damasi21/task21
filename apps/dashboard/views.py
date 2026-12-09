from django.shortcuts import render
from apps.companies.utils import require_selected_company, get_selected_company
from apps.customers.models import Customer
from apps.opportunities.models import Opportunity
from apps.tasks.models import Task
from apps.proposals.models import Proposal

@require_selected_company
def home(request):
    company = get_selected_company(request)
    counts = {
        "customers": Customer.objects.filter(company=company, is_active=True).count(),
        "negotiations": Opportunity.objects.filter(company=company, is_active=True).count(),
        "proposals": Proposal.objects.filter(company=company, is_active=True, status="sent").count(),
        "tasks": Task.objects.filter(company=company, is_active=True, status__in=["todo", "in_progress", "pending"]).count(),
    }
    return render(request, "dashboard/home.html", {"counts": counts})
