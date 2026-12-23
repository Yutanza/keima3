from django.urls import path
from race import views

app_name = "race"

urlpatterns = [
    path("", views.race_list_create, name="list"),
    path(
        "private/slots/<int:year>/<int:month>/<int:day>/<str:track_id>/",
        views.private_race_slots,
        name="private_slots",
    ),
    path(
        "private/create/<int:year>/<int:month>/<int:day>/<int:slot>/<str:track_id>/",
        views.private_race_create,
        name="private_create",
    ),
    path("<str:race_id>/entry/", views.race_entry, name="entry"),
    path("<str:race_id>/confirm/", views.race_confirm, name="confirm"),
    path("<str:race_id>/run/", views.race_run, name="run"),
    path("<str:race_id>/result/", views.race_result, name="result"),
    path("horse/<str:horse_id>/", views.horse_detail, name="horse_detail"),
]
