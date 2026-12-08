from django.shortcuts import redirect
from django.urls import reverse

from .models import Company


SESSION_COMPANY_KEY = "selected_company_id"


def get_user_companies(user):
    if not user.is_authenticated:
        return Company.objects.none()

    if user.is_superuser:
        return Company.objects.filter(is_active=True)

    return Company.objects.filter(
        memberships__user=user,
        memberships__is_active=True,
        is_active=True,
    ).distinct()


def get_selected_company(request):
    company_id = request.session.get(SESSION_COMPANY_KEY)

    if not company_id:
        return None

    return get_user_companies(request.user).filter(pk=company_id).first()


def set_selected_company(request, company):
    request.session[SESSION_COMPANY_KEY] = company.pk


def clear_selected_company(request):
    request.session.pop(SESSION_COMPANY_KEY, None)


def require_selected_company(view_func):
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('accounts:login')}?next={request.path}")

        if not get_selected_company(request):
            return redirect(f"{reverse('companies:select')}?next={request.path}")

        return view_func(request, *args, **kwargs)

    return wrapped
