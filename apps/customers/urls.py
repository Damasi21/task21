from django.urls import path

from . import views

app_name = "customers"

urlpatterns = [
    path("planilha/modelo/", views.spreadsheet_template, name="spreadsheet_template"),
    path("planilha/importar/", views.spreadsheet_import, name="spreadsheet_import"),
    path("", views.customer_list, name="list"),
    path("novo/", views.customer_create, name="create"),
    path("visao-360/", views.customer_list, name="overview_list"),
    path("visao-360/grupos/", views.overview_groups, name="overview_groups"),
    path("visao-360/grupos/<int:pk>/", views.group_detail, name="group_detail"),
    path("<int:pk>/", views.customer_detail, name="detail"),
    path("<int:pk>/editar/", views.customer_update, name="update"),
    path("<int:pk>/excluir/", views.customer_delete, name="delete"),
]
