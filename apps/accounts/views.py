from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.urls import reverse


def login_view(request):
    if request.user.is_authenticated:
        return redirect("companies:select")

    next_url = request.GET.get("next") or request.POST.get("next") or reverse("companies:select")

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            login(request, form.get_user())
            return redirect(next_url)
    else:
        form = AuthenticationForm(request)

    return render(request, "accounts/login.html", {"form": form, "next_url": next_url})


def logout_view(request):
    logout(request)
    return redirect("accounts:login")
