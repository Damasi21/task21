from django.contrib import messages
from django.db.models import Q
from django.db.models import Value
from django.db.models.functions import Replace
import re
from django.forms import inlineformset_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.conf import settings
from django.http import FileResponse
from .spreadsheets import SpreadsheetImportError, import_customers

from apps.contacts.models import Contact
from apps.companies.utils import get_selected_company, require_selected_company

from .forms import ContactForm, CustomerForm
from .models import Customer
from apps.maps.geocoding import GeocodingError, address_values, locate_address


ContactFormSet = inlineformset_factory(
    Customer,
    Contact,
    form=ContactForm,
    extra=1,
    can_delete=True,
)


@require_selected_company
def spreadsheet_template(request):
    path = settings.BASE_DIR / "static" / "downloads" / "modelo_clientes.xlsx"
    from io import BytesIO
    from copy import copy
    from openpyxl import load_workbook
    from .spreadsheets import HEADERS
    workbook = load_workbook(path)
    sheet = workbook["Clientes"]
    old_headers = [cell.value for cell in sheet[1]]
    for title in ("Instagram", "LinkedIn"):
        if title not in old_headers:
            column = old_headers.index("Site") + 2
            sheet.insert_cols(column)
            for row in sheet.iter_rows(min_row=1, max_row=sheet.max_row, min_col=column, max_col=column):
                cell = row[0]
                cell._style = copy(sheet.cell(cell.row, column - 1)._style)
            sheet.cell(1, column, title)
            old_headers.insert(column - 1, title)
    # Align the two social columns with the schema's declared order.
    for index, title in enumerate(HEADERS, start=1):
        sheet.cell(1, index, title)
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename="modelo_clientes.xlsx")


@require_selected_company
def spreadsheet_import(request):
    errors = []
    if request.method == "POST":
        upload = request.FILES.get("spreadsheet")
        if not upload:
            errors = ["Selecione a planilha .xlsx para importar."]
        else:
            try:
                import_customers(upload, get_selected_company(request))
                messages.success(request, "Salvo com sucesso")
                return redirect("customers:list")
            except SpreadsheetImportError as exc:
                errors = exc.errors
    return render(request, "customers/import.html", {"errors": errors})


@require_selected_company
def customer_list(request):
    overview_mode = request.resolver_match.url_name == "overview_list"
    query = request.GET.get("q", "").strip()
    company = get_selected_company(request)
    customers = (
        Customer.objects.select_related("company", "owner", "salesperson")
        .prefetch_related("tags")
        .filter(company=company, is_active=True)
    )
    filters = {name: request.GET.get(name, "").strip() for name in (
        "client", "tax_id", "phone", "whatsapp", "segment", "salesperson", "status"
    )}
    segments = list(customers.exclude(segment="").order_by("segment").values_list("segment", flat=True).distinct())
    statuses = list(customers.exclude(status="").order_by("status").values_list("status", flat=True).distinct())
    salespeople = list(customers.filter(salesperson__isnull=False).order_by("salesperson__name")
                       .values_list("salesperson_id", "salesperson__name").distinct())

    if filters["client"]:
        value = filters["client"]
        customers = customers.filter(Q(name__icontains=value) | Q(suggested_name__icontains=value) | Q(trading_name__icontains=value))
    for name in ("tax_id", "phone", "whatsapp"):
        value = filters[name]
        if value:
            digits = re.sub(r"\D", "", value)
            if digits:
                expression = name
                for character in (".", "-", "/", "(", ")", " ", "+"):
                    expression = Replace(expression, Value(character), Value(""))
                customers = customers.alias(**{f"digits_{name}": expression}).filter(**{f"digits_{name}__contains": digits})
            else:
                customers = customers.filter(**{f"{name}__icontains": value})
    for name in ("segment", "status"):
        if filters[name]:
            customers = customers.filter(**{name: "" if filters[name] == "__empty__" else filters[name]})
    if filters["salesperson"] == "__empty__":
        customers = customers.filter(salesperson__isnull=True)
    elif filters["salesperson"]:
        customers = customers.filter(salesperson_id=filters["salesperson"]) if filters["salesperson"].isdigit() else customers.none()

    if query:
        customers = customers.filter(
            Q(name__icontains=query)
            | Q(suggested_name__icontains=query)
            | Q(trading_name__icontains=query)
            | Q(tax_id__icontains=query)
        )

    return render(
        request,
        "customers/list.html",
        {"customers": customers[:100], "query": query, "company": company, "overview_mode": overview_mode,
         "filters": filters, "segments": segments, "statuses": statuses, "salespeople": salespeople},
    )


@require_selected_company
def customer_create(request):
    return _customer_form(request)


@require_selected_company
def customer_update(request, pk):
    company = get_selected_company(request)
    customer = get_object_or_404(Customer, pk=pk, company=company, is_active=True)
    return _customer_form(request, customer)


@require_POST
@require_selected_company
def customer_delete(request, pk):
    company = get_selected_company(request)
    customer = get_object_or_404(Customer, pk=pk, company=company, is_active=True)
    customer.is_active = False
    customer.save(update_fields=["is_active", "updated_at"])
    return redirect(reverse("customers:list"))


def _customer_form(request, customer=None):
    company = get_selected_company(request)
    instance = customer or Customer()
    original_address = address_values(instance)
    original_coordinates = (instance.latitude, instance.longitude)

    if request.method == "POST":
        form = CustomerForm(request.POST, request.FILES, instance=instance, company=company)
        formset = ContactFormSet(request.POST, instance=instance, prefix="contacts")

        if form.is_valid() and formset.is_valid():
            customer = form.save(commit=False)
            customer.company = company
            address_changed = address_values(customer) != original_address
            coordinates_changed = (customer.latitude, customer.longitude) != original_coordinates
            if (address_changed and not coordinates_changed) or customer.latitude is None or customer.longitude is None:
                customer.latitude = customer.longitude = None
                if customer.address_line and customer.city and customer.state:
                    try:
                        location = locate_address(customer)
                        customer.latitude = location["latitude"]
                        customer.longitude = location["longitude"]
                        if location.get("approximate"):
                            messages.warning(request, "Localização aproximada encontrada. Confira o pino no mapa e ajuste as coordenadas, se necessário.")
                    except GeocodingError:
                        messages.warning(request, "Cliente salvo, mas o endereço não foi localizado. Revise o endereço ou informe latitude e longitude para aparecer no mapa.")
            customer.save()
            form.save_m2m()
            contacts = formset.save(commit=False)

            for deleted_contact in formset.deleted_objects:
                deleted_contact.delete()

            for contact in contacts:
                contact.company = customer.company
                contact.customer = customer
                contact.save()

            messages.success(request, "Salvo com sucesso")
            return redirect(reverse("customers:list"))
    else:
        form = CustomerForm(instance=instance, company=company)
        formset = ContactFormSet(instance=instance, prefix="contacts")

    return render(
        request,
        "customers/form.html",
        {"customer": customer, "form": form, "formset": formset, "company": company},
    )


@require_selected_company
def customer_detail(request, pk):
    from .overview import overview_context
    company = get_selected_company(request)
    customer = get_object_or_404(Customer.objects.select_related("salesperson", "group"), pk=pk, company=company, is_active=True)
    context = overview_context(company, Customer.objects.filter(company=company, pk=customer.pk, is_active=True))
    context["customer"] = customer
    return render(request, "customers/detail.html", context)


@require_selected_company
def overview_groups(request):
    from django.core.paginator import Paginator
    from django.db.models import Count
    from apps.configurations.models import CustomerGroup
    company = get_selected_company(request)
    query = request.GET.get("q", "").strip()
    groups = CustomerGroup.objects.filter(company=company, is_active=True).annotate(
        member_count=Count("customers", filter=Q(customers__company=company, customers__is_active=True))).order_by("name", "pk")
    if query:
        groups = groups.filter(name__icontains=query)
    page = Paginator(groups, 30).get_page(request.GET.get("page"))
    return render(request, "customers/overview_groups.html", {"groups": page, "page_obj": page, "query": query, "group_mode": True})


@require_selected_company
def group_detail(request, pk):
    from apps.configurations.models import CustomerGroup
    from .overview import overview_context
    company = get_selected_company(request)
    group = get_object_or_404(CustomerGroup, company=company, pk=pk, is_active=True)
    members = Customer.objects.filter(company=company, group=group, is_active=True).order_by("suggested_name", "name", "pk")
    context = overview_context(company, members)
    context.update(group=group, members=members, group_mode=True)
    return render(request, "customers/group_detail.html", context)
