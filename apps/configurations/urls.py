from django.urls import path

from . import views

app_name = "configurations"

urlpatterns = [
    path("", views.home, name="home"),
    path("cadastros/", views.registration_settings, name="registrations"),
    path("kan-ban/", views.kanban, name="kanban"),
    path("negociacoes/", views.negotiation_settings, name="negotiations"),
    path("negociacoes/concorrentes/", views.competitors, name="competitors"),
    path("projetos/", views.project_settings, name="projects"),
    path("projetos/etapas/", views.project_stages, name="project_stages"),
    path("projetos/envolvidos/", views.project_roles, name="project_roles"),
    path("propostas/", views.proposal_settings, name="proposals"),
    path("parametro/", views.parameters, name="parameters"),
    path("parametro/imagem-empresa/", views.company_logo, name="company_logo"),
    path("parametro/omie/", views.omie, name="omie"),
    path("parametro/omie/importar/", views.omie_import_start, name="omie_import_start"),
    path("parametro/omie/importar/<int:job_id>/", views.omie_import_step, name="omie_import_step"),
    path("<str:config_type>/", views.manage, name="manage"),
]
