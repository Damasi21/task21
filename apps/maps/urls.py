from django.urls import path

from . import views

app_name = "maps"
urlpatterns = [
    path("", views.home, name="home"),
    path("localizar/", views.locate, name="locate"),
]
