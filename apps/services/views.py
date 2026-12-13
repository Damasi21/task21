from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from apps.companies.utils import get_selected_company, require_selected_company
from .forms import ServiceForm
from .models import Service


@require_selected_company
def service_list(request):
    items = Service.objects.filter(company=get_selected_company(request), is_active=True)
    query = request.GET.get('q', '').strip()
    if query:
        items = items.filter(Q(name__icontains=query) | Q(code__icontains=query) | Q(category__icontains=query))
    page = Paginator(items.order_by('name', 'pk'), 30).get_page(request.GET.get('page'))
    return render(request, 'services/list.html', {'page_obj': page, 'query': query})


@require_selected_company
def service_form(request, pk=None):
    company = get_selected_company(request)
    service = get_object_or_404(Service, company=company, is_active=True, pk=pk) if pk else Service(company=company)
    form = ServiceForm(request.POST if request.method == 'POST' else None, instance=service)
    fiscal_names = ['nbs_code', 'taxation_type', 'municipal_service_code', 'iss_rate']
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Salvo com sucesso')
        return redirect('services:list')
    return render(request, 'services/form.html', {'form': form, 'service': service,
        'main_fields': [form[name] for name in form.fields if name not in fiscal_names],
        'fiscal_fields': [form[name] for name in fiscal_names]})
