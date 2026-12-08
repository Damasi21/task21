from django.urls import path
from functools import partial
from apps.common.workspace import catalog
app_name = "services"
urlpatterns = [path("", partial(catalog, kind="services"), name="list"), path("novo/", partial(catalog, kind="services"), name="create"), path("<int:pk>/editar/", partial(catalog, kind="services"), name="update")]
