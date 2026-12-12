from django.urls import path
from bank import views

app_name = "bank"

urlpatterns = [
    path("", views.bank_index, name="index"),
    path("trade/", views.bank_trade, name="trade"),
]
