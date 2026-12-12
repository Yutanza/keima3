from django.urls import path
from account import views

app_name = "account"

urlpatterns = [
    path("", views.account_mypage, name="mypage"),
    path("switch/", views.account_switch, name="switch"),
]
