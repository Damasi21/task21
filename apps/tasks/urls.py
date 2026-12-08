from django.urls import path
from .views import workspace
app_name = "tasks"
urlpatterns = [path("", workspace, name="list"), path("nova/", workspace, name="create"), path("<int:pk>/editar/", workspace, name="update")]
