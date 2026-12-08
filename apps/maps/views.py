from django.conf import settings
from django.db.models import Prefetch
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.companies.utils import get_selected_company, require_selected_company
from apps.contacts.models import Contact
from apps.customers.models import Customer
from .geocoding import GeocodingError, locate_address


@require_selected_company
def home(request):
    company = get_selected_company(request)
    customers = Customer.objects.filter(company=company, is_active=True).select_related("group", "salesperson").prefetch_related(
        Prefetch("contacts", queryset=Contact.objects.filter(company=company, is_active=True, is_primary=True), to_attr="primary_contacts")
    )
    points, pending = [], []
    for customer in customers:
        contact = customer.primary_contacts[0] if customer.primary_contacts else None
        point = {
            "id": customer.pk, "name": customer.suggested_name or customer.name,
            "status": customer.status, "group": str(customer.group) if customer.group else "",
            "salesperson": str(customer.salesperson) if customer.salesperson else "",
            "salesperson_id": str(customer.salesperson_id or ""), "segment": customer.segment,
            "contact": contact.name if contact else "",
            "phone": contact.phone if contact else "", "whatsapp": contact.whatsapp if contact else "",
            "edit_url": reverse("customers:update", args=[customer.pk]),
        }
        if customer.latitude is None or customer.longitude is None or not (-90 <= customer.latitude <= 90 and -180 <= customer.longitude <= 180):
            pending.append(point)
        else:
            point.update(latitude=float(customer.latitude), longitude=float(customer.longitude))
            points.append(point)
    all_customers = points + pending
    return render(request, "maps/home.html", {
        "points": points, "pending": pending, "total": len(all_customers),
        "salespeople": sorted({(p["salesperson_id"], p["salesperson"]) for p in all_customers if p["salesperson_id"]}, key=lambda p: p[1]),
        "segments": sorted({p["segment"] for p in all_customers if p["segment"]}),
        "statuses": sorted({p["status"] for p in all_customers if p["status"]}),
        "tile_url": settings.MAP_TILE_URL,
    })


@require_POST
@require_selected_company
def locate(request):
    try:
        return JsonResponse({"ok": True, **locate_address(request.POST.dict())})
    except GeocodingError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
