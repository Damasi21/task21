from django.shortcuts import render

from apps.companies.utils import require_selected_company

@require_selected_company
def home(request):
    return render(request, "dashboard/home.html")
