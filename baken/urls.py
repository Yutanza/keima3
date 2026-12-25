from django.urls import path
from baken import views

app_name = "baken"

urlpatterns = [
    path("history/", views.馬券履歴, name="history"),
    path("<str:race_id>/odds/", views.買目払戻倍率, name="odds_preview"),
    path("<str:race_id>/", views.馬券出走表, name="entry"),
]
