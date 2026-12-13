from django.urls import path
from . import views
app_name = 'proposals'
urlpatterns = [path('', views.proposal_list, name='list'), path('incluir/', views.proposal_form, name='create'), path('clientes/buscar/', views.customer_search, name='customer_search'), path('<int:pk>/editar/', views.proposal_form, name='update')]
