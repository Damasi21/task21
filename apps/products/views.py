from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from apps.companies.utils import get_selected_company, require_selected_company
from .forms import ProductForm
from .models import Product


@require_selected_company
def product_list(request):
    items = Product.objects.filter(company=get_selected_company(request), is_active=True)
    query = request.GET.get('q', '').strip()
    if query:
        items = items.filter(Q(name__icontains=query) | Q(sku__icontains=query) | Q(category__icontains=query))
    page = Paginator(items.order_by('name', 'pk'), 30).get_page(request.GET.get('page'))
    return render(request, 'products/list.html', {'page_obj': page, 'query': query})


@require_selected_company
def product_form(request, pk=None):
    company = get_selected_company(request)
    product = get_object_or_404(Product, company=company, is_active=True, pk=pk) if pk else Product(company=company)
    form = ProductForm(request.POST if request.method == 'POST' else None, request.FILES or None, instance=product)
    fiscal_names = ['ncm', 'sped_item', 'merchandise_origin', 'cest', 'ean_gtin']
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Salvo com sucesso')
        return redirect('products:list')
    return render(request, 'products/form.html', {'form': form, 'product': product,
        'main_fields': [form[name] for name in form.fields if name not in fiscal_names],
        'fiscal_fields': [form[name] for name in fiscal_names]})
