from django.urls import path
from . import views

app_name = "opportunities"
urlpatterns = [
    path("kanban/", views.kanban, name="kanban"),
    path("kanban/mover/<int:opportunity_id>/", views.move, name="move"),
    path("oportunidades/", views.negotiation_list, name="list"),
    path("oportunidades/nova/", views.negotiation_form, name="create"),
    path("oportunidades/clientes/buscar/", views.customer_search, name="customer_search"),
    path("oportunidades/<int:pk>/", views.negotiation_detail, name="detail"),
    path("oportunidades/<int:pk>/concorrentes/", views.manage_competitor, name="manage_competitor"),
    path("oportunidades/<int:pk>/editar/", views.negotiation_form, name="update"),
    path("oportunidades/<int:pk>/proposta/vincular/", views.link_proposal, name="link_proposal"),
    path("oportunidades/<int:pk>/tarefas/nova/", views.task_form, name="task_create"),
    path("oportunidades/<int:pk>/tarefas/<int:task_id>/editar/", views.task_form, name="task_update"),
    path("oportunidades/<int:pk>/tarefas/<int:task_id>/concluir/", views.task_complete, name="task_complete"),
]
