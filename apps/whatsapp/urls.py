from django.urls import path

from . import views

app_name = "whatsapp"

urlpatterns = [
    path("", views.chat, name="chat"),
    path("cliente/<int:customer_id>/", views.chat, name="chat_customer"),
    path("cliente/<int:customer_id>/enviar/", views.send_message, name="send"),
]
