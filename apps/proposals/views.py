from decimal import Decimal, ROUND_HALF_UP
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from apps.companies.utils import get_selected_company, require_selected_company
from apps.customers.models import Customer
from apps.products.models import Product
from apps.services.models import Service
from .models import Proposal, ProposalItem
from .numbering import allocate_proposal_number
from .forms import ProposalForm, ItemFormSet


def proposal_scope(company):
    return Proposal.objects.filter(company=company, is_active=True, customer__company=company)


@require_selected_company
def proposal_list(request):
    company = get_selected_company(request)
    items = proposal_scope(company).select_related('customer', 'customer__salesperson')
    query = request.GET.get('q', '').strip()
    if query:
        items = items.filter(Q(code__icontains=query) | Q(customer__name__icontains=query) | Q(customer__suggested_name__icontains=query))
    return render(request, 'proposals/list.html', {'page_obj': Paginator(items.order_by('-created_at', '-pk'), 30).get_page(request.GET.get('page')), 'query':query})


@require_selected_company
def customer_search(request):
    company = get_selected_company(request)
    items = Customer.objects.filter(company=company, is_active=True).select_related('salesperson')
    q = request.GET.get('q', '').strip()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(suggested_name__icontains=q) | Q(trading_name__icontains=q) | Q(tax_id__icontains=q))
    page = Paginator(items.order_by('name', 'pk'), 20).get_page(request.GET.get('page'))
    return JsonResponse({'customers':[{'id':c.pk, 'name':c.suggested_name or c.name, 'tax_id':c.tax_id, 'seller':c.salesperson.name if c.salesperson and c.salesperson.company_id == company.pk else 'Não informado'} for c in page], 'page':page.number, 'has_next':page.has_next(), 'has_previous':page.has_previous()})


@require_selected_company
def proposal_form(request, pk=None):
    company = get_selected_company(request)
    with transaction.atomic():
        proposal = get_object_or_404(proposal_scope(company).select_for_update(), pk=pk) if pk else Proposal(company=company)
        data = request.POST if request.method == 'POST' else None
        initial = {}
        if not pk and request.GET.get('project','').isdigit():
            initial['project'] = request.GET['project']
        form = ProposalForm(data, instance=proposal, company=company, initial=initial)
        sets = {}
        for kind in ['products', 'services']:
            qs = ProposalItem.objects.filter(proposal=proposal, company=company) if proposal.pk else ProposalItem.objects.none()
            qs = qs.filter(service__isnull=(kind == 'products'))
            sets[kind] = ItemFormSet(data, instance=proposal, prefix=kind, queryset=qs, company=company, kind=kind, form_kwargs={'company':company, 'proposal':proposal, 'kind':kind})
        valid = False
        if data is not None:
            results = [form.is_valid()] + [fs.is_valid() for fs in sets.values()]
            valid = all(results)
        totals = {'products':Decimal('0'), 'services':Decimal('0')}
        if valid:
            for kind, fs in sets.items():
                for row in fs.forms:
                    values = row.cleaned_data
                    if values and not values.get('DELETE'):
                        totals[kind] += (values['quantity'] * values['unit_price']).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            subtotal = sum(totals.values())
            total = subtotal + form.cleaned_data['freight_amount'] - form.cleaned_data['discount']
            if total < 0 or total >= Decimal('10000000000') or subtotal >= Decimal('10000000000'):
                form.add_error('discount', 'Confira os valores: o total não pode ser negativo ou exceder o limite permitido.')
                valid = False
        if valid:
            obj = form.save(commit=False)
            if not obj.code:
                obj.code = allocate_proposal_number(company)
            if not obj.title:
                obj.title = 'Proposta para ' + (obj.customer.suggested_name or obj.customer.name)[:160]
            obj.subtotal, obj.total = subtotal, total
            obj.save()
            for fs in sets.values():
                fs.instance = obj
                changed = fs.save(commit=False)
                for deleted in fs.deleted_objects:
                    deleted.delete()
                for item in changed:
                    item.company = company
                    item.proposal = obj
                    item.total = (item.quantity * item.unit_price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                    item.save()
                # Recalculate unchanged rows too; totals never come from the browser.
                for item in obj.items.filter(company=company):
                    line_total = (item.quantity * item.unit_price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                    if item.total != line_total:
                        item.total = line_total
                        item.save(update_fields=['total'])
            messages.success(request, 'Proposta salva com sucesso')
            return redirect('proposals:update', pk=obj.pk)
        selected_id = str(form['customer'].value() or '')
        customer = form.fields['customer'].queryset.select_related('salesperson').filter(pk=selected_id).first() if selected_id.isdecimal() else None
        catalog = {}
        for kind, model in [('products',Product),('services',Service)]:
            catalog[kind] = {str(item.pk):{'name':item.name, 'price':str(item.unit_price if kind=='products' else item.base_price)} for item in model.objects.filter(company=company,is_active=True)}
        if data is None:
            for kind, fs in sets.items():
                totals[kind] = sum((i.quantity*i.unit_price for i in fs.get_queryset()), Decimal('0'))
        return render(request, 'proposals/form.html', {'form':form, 'proposal':proposal, 'products':sets['products'], 'services':sets['services'], 'customer':customer, 'seller':customer.salesperson if customer and customer.salesperson and customer.salesperson.company_id == company.pk else None, 'catalog':catalog, 'totals':totals})
