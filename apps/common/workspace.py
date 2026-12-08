from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from apps.companies.utils import require_selected_company, get_selected_company
from apps.products.models import Product
from apps.services.models import Service

CATALOGS = {"products": (Product, "Produtos", ["name", "sku", "category", "description", "unit_price", "image"]),
            "services": (Service, "Serviços", ["name", "category", "description", "base_price", "estimated_hours"])}

@require_selected_company
def catalog(request, kind, pk=None):
    model, title, fields = CATALOGS[kind]
    company = get_selected_company(request)
    items = model.objects.filter(company=company, is_active=True)
    base = reverse(kind + ":list")
    if pk is not None or request.resolver_match.url_name == "create":
        obj = get_object_or_404(items, pk=pk) if pk is not None else model(company=company)
        form_class = forms.modelform_factory(model, fields=fields, labels={"name": "Nome", "sku": "Código", "category": "Categoria", "description": "Descrição", "unit_price": "Preço unitário", "base_price": "Preço base", "estimated_hours": "Horas estimadas", "image": "Imagem"})
        form = form_class(request.POST or None, request.FILES or None, instance=obj)
        for name, field in form.fields.items():
            field.widget.attrs["class"] = "form-control"
            if name in ("unit_price", "base_price", "estimated_hours"):
                field.min_value = 0
                from django.core.validators import MinValueValidator
                field.validators.append(MinValueValidator(0))
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, "Salvo com sucesso")
            return redirect(base)
        return render(request, "workspace/form.html", {"title": title, "form": form, "back": base})
    q = request.GET.get("q", "").strip()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(category__icontains=q))
    page = Paginator(items, 30).get_page(request.GET.get("page"))
    rows = [{"name": x.name, "detail": x.category, "value": x.unit_price if kind == "products" else x.base_price, "url": reverse(kind + ":update", args=[x.pk])} for x in page]
    return render(request, "workspace/list.html", {"title": title, "rows": rows, "page_obj": page, "query": q, "create_url": reverse(kind + ":create"), "catalog": True})
