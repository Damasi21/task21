from django.urls import path

from . import views

app_name = "integrations"

urlpatterns = [
    path("cnpj-ws/cnpj/<str:cnpj>/", views.cnpj_ws_cnpj, name="cnpj_ws_cnpj"),
]
