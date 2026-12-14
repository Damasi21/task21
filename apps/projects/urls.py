from django.urls import path
from . import views
app_name='projects'
urlpatterns=[path('<int:pk>/atividades/<int:task_id>/atualizar/',views.activity_update,name='activity_update'),path('<int:pk>/observacoes/',views.project_notes,name='notes'),path('<int:pk>/envolvidos/incluir/',views.participant_form,name='participant_create'),path('<int:pk>/envolvidos/<int:participant_id>/editar/',views.participant_form,name='participant_update'),path('<int:pk>/envolvidos/<int:participant_id>/excluir/',views.participant_delete,name='participant_delete'),path('',views.project_list,name='list'),path('incluir/',views.project_form,name='create'),path('<int:pk>/',views.project_detail,name='detail'),path('<int:pk>/editar/',views.project_form,name='update')]
