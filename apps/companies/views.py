from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import CompanyForm
from .models import CompanyMembership
from .utils import clear_selected_company, get_user_companies, set_selected_company


@login_required(login_url="accounts:login")
def company_select(request):
    companies = get_user_companies(request.user)
    next_url = request.GET.get("next") or request.POST.get("next") or reverse("dashboard:home")

    if request.method == "POST":
        company = companies.filter(pk=request.POST.get("company_id")).first()

        if company:
            set_selected_company(request, company)
            return redirect(next_url)

    return render(
        request,
        "companies/select.html",
        {
            "companies": companies,
            "next_url": next_url,
        },
    )


@login_required(login_url="accounts:login")
def company_switch(request):
    clear_selected_company(request)
    return redirect("companies:select")


@login_required(login_url="accounts:login")
def company_create(request):
    if request.method == "POST":
        form = CompanyForm(request.POST, request.FILES)

        if form.is_valid():
            company = form.save()
            CompanyMembership.objects.get_or_create(
                company=company,
                user=request.user,
                defaults={"role": CompanyMembership.Role.OWNER},
            )
            return redirect("companies:select")
    else:
        form = CompanyForm()

    return render(request, "companies/form.html", {"form": form})
