"""360° scopes follow current customer membership; history stays on the customer."""
from decimal import Decimal
from django.db.models import Count, Sum, Q
from django.utils import timezone
from apps.opportunities.models import Opportunity
from apps.proposals.models import Proposal
from apps.tasks.models import Task
from apps.contacts.models import Contact
from apps.interactions.models import Interaction


def overview_context(company, customers):
    scope = {"company": company, "customer__in": customers, "is_active": True}
    negotiations = Opportunity.objects.filter(**scope)
    proposals = Proposal.objects.filter(**scope)
    tasks = Task.objects.filter(**scope)
    # Aggregate each dataset independently, avoiding multiplication through joins.
    money = negotiations.aggregate(total=Sum("amount"), won=Sum("amount", filter=Q(stage="won")), lost=Sum("amount", filter=Q(stage="lost")), open=Sum("amount", filter=~Q(stage__in=["won", "lost"])))
    counts = tasks.aggregate(total=Count("pk"), done=Count("pk", filter=Q(status="done")), effective=Count("pk", filter=Q(status="done", outcome="effective")), ineffective=Count("pk", filter=Q(status="done", outcome__in=["ineffective", "no_response", "busy"])), unclassified=Count("pk", filter=Q(status="done", outcome="")), overdue=Count("pk", filter=Q(status__in=["todo", "in_progress", "pending"], due_at__lt=timezone.now())))
    contacts = Contact.objects.filter(**scope)
    interactions = Interaction.objects.filter(**scope)
    done = counts["done"]
    metrics = {**counts, **{key+"_amount": value or Decimal("0") for key, value in money.items()}, "proposal_count": proposals.count(), "negotiation_count": negotiations.count(), "customer_count": customers.count()}
    metrics["contact_count"] = contacts.count()
    metrics["interaction_count"] = interactions.count()
    metrics["completion_percent"] = round(100*done/counts["total"]) if counts["total"] else 0
    metrics["effective_percent"] = round(100*counts["effective"]/done) if done else 0
    metrics["classified_percent"] = round(100*(counts["effective"]+counts["ineffective"])/done) if done else 0
    return {
        "metrics": metrics,
        "contacts": contacts.select_related("customer"),
        "negotiations": negotiations.select_related("kanban_column", "customer"),
        "proposals": proposals.select_related("customer"),
        "tasks": tasks.select_related("assigned_to", "customer"),
        "interactions": interactions.select_related("customer")[:100],
    }
