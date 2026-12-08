from django.urls import path

from . import views

app_name = "companies"

urlpatterns = [
    path("selecionar/", views.company_select, name="select"),
    path("nova/", views.company_create, name="create"),
    path("trocar/", views.company_switch, name="switch"),
]
