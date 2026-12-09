"""Routes REST des tournées."""

from django.urls import path

from apps.tournees.views import TourneeCreationView, TourneeDetailView

app_name = "tournees"

urlpatterns = [
    path("", TourneeCreationView.as_view(), name="tournee-create"),
    path("<int:pk>/", TourneeDetailView.as_view(), name="tournee-detail"),
]
