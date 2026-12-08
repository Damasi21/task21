from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.companies.utils import get_selected_company, require_selected_company
from apps.customers.models import Customer
from apps.contacts.models import Contact

from .models import WhatsAppAccount, WhatsAppMessage


def get_contact(company, customer, contact_id):
    if not str(contact_id).isdecimal():
        raise Http404
    return get_object_or_404(Contact, pk=contact_id, company=company, customer=customer, is_active=True)


@require_selected_company
def chat(request, customer_id=None):
    company = get_selected_company(request)
    query = request.GET.get("q", "").strip()

    messages = (
        WhatsAppMessage.objects.select_related("customer", "contact", "account")
        .filter(company=company, is_active=True)
        .order_by("-created_at")
    )

    if query:
        messages = messages.filter(
            Q(content__icontains=query)
            | Q(customer__name__icontains=query)
            | Q(contact__name__icontains=query)
        )

    conversations = []
    seen_customers = set()

    for message in messages:
        key = message.customer_id or f"message-{message.pk}"
        if key in seen_customers:
            continue

        seen_customers.add(key)
        conversations.append(message)

    selected_conversation = None
    selected_customer = None
    selected_contact = None

    if customer_id:
        selected_customer = get_object_or_404(Customer, pk=customer_id, company=company, is_active=True)
        selected_conversation = (
            WhatsAppMessage.objects.select_related("customer", "contact", "account")
            .filter(company=company, customer_id=customer_id, is_active=True)
            .order_by("-created_at")
            .first()
        )
    elif conversations:
        selected_conversation = conversations[0]
        selected_customer = selected_conversation.customer

    if selected_customer and request.GET.get("contact"):
        selected_contact = get_contact(company, selected_customer, request.GET["contact"])

    thread = WhatsAppMessage.objects.none()

    if selected_customer:
        thread = (
            WhatsAppMessage.objects.select_related("customer", "contact", "account")
            .filter(company=company, customer=selected_customer, is_active=True)
            .order_by("created_at")
        )
    elif selected_conversation:
        thread = (
            WhatsAppMessage.objects.select_related("customer", "contact", "account")
            .filter(company=company, is_active=True)
            .order_by("created_at")
        )

        if selected_conversation.customer_id:
            thread = thread.filter(customer_id=selected_conversation.customer_id)
        else:
            thread = thread.filter(pk=selected_conversation.pk)

    if selected_contact:
        thread = thread.filter(contact=selected_contact)

    return render(
        request,
        "whatsapp/chat.html",
        {
            "company": company,
            "conversations": conversations,
            "query": query,
            "selected_conversation": selected_conversation,
            "selected_customer": selected_customer,
            "selected_contact": selected_contact,
            "thread": thread,
        },
    )


@require_POST
@require_selected_company
def send_message(request, customer_id):
    company = get_selected_company(request)
    customer = get_object_or_404(Customer, pk=customer_id, company=company, is_active=True)
    content = request.POST.get("content", "").strip()
    contact = get_contact(company, customer, request.POST["contact"]) if request.POST.get("contact") else None
    chat_url = reverse("whatsapp:chat_customer", kwargs={"customer_id": customer_id})
    if contact:
        chat_url += f"?contact={contact.pk}"

    if not content:
        return redirect(chat_url)

    previous_messages = (
        WhatsAppMessage.objects.select_related("customer", "contact", "account")
        .filter(company=company, customer_id=customer_id, is_active=True)
    )
    if contact:
        previous_messages = previous_messages.filter(contact=contact)
    last_message = previous_messages.order_by("-created_at").first()
    account = last_message.account if last_message else WhatsAppAccount.objects.filter(company=company, is_active=True).first()

    WhatsAppMessage.objects.create(
        company=company,
        account=account,
        customer=customer,
        contact=contact or (last_message.contact if last_message else None),
        direction=WhatsAppMessage.Direction.OUTBOUND,
        status=WhatsAppMessage.Status.QUEUED,
        content=content,
        sent_at=timezone.now(),
    )

    return redirect(chat_url)
