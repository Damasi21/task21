from django.urls import path
from functools import partial
from apps.common.workspace import catalog
app_name = "products"
urlpatterns = [path("", partial(catalog, kind="products"), name="list"), path("novo/", partial(catalog, kind="products"), name="create"), path("<int:pk>/editar/", partial(catalog, kind="products"), name="update")]
