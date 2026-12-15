from django.urls import path
from baken import views

app_name = "baken"

urlpatterns = [
    path("history/", views.baken_history, name="history"),
    path("<str:race_id>/odds/", views.baken_odds_preview, name="odds_preview"),
    path("<str:race_id>/", views.baken_entry, name="entry"),
]
