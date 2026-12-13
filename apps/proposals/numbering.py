from django.db import transaction
from django.db.models import F
from apps.companies.models import Company
from apps.configurations.models import ProposalSettings
from .models import Proposal


def minimum_next_number(company):
    numbers = [int(code) for code in Proposal.objects.filter(company=company).values_list('code', flat=True) if code.isascii() and code.isdecimal()]
    return max(numbers, default=0) + 1


@transaction.atomic
def allocate_proposal_number(company):
    # Serialize numbering and settings changes per company, including SQLite.
    Company.objects.filter(pk=company.pk).update(is_active=F('is_active'))
    settings, _ = ProposalSettings.objects.get_or_create(company=company)
    number = max(settings.next_number, minimum_next_number(company))
    settings.next_number = number + 1
    settings.save(update_fields=['next_number'])
    return f'{number:06d}'
