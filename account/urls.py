from django.urls import path
from account import views

app_name = "account"

urlpatterns = [
    path("", views.登録表示, name="mypage"),
    path("switch/", views.登録切替, name="switch"),
]
