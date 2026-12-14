from django.urls import path
from . import views
app_name='projects'
urlpatterns=[path('',views.project_list,name='list'),path('incluir/',views.project_form,name='create'),path('<int:pk>/',views.project_detail,name='detail'),path('<int:pk>/editar/',views.project_form,name='update')]
