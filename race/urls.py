from django.urls import path
from race import views

app_name = "race"

urlpatterns = [
    path("", views.race_list_create, name="list"),
    path("<str:race_id>/run/", views.race_run, name="run"),
    path("<str:race_id>/result/", views.race_result, name="result"),
    path("horse/<str:horse_id>/", views.horse_detail, name="horse_detail"),
]
