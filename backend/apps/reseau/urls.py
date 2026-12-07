"""Routes du réseau routier : /api/reseau/points/ et /api/reseau/troncons/ (Serena)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.reseau.views import PointRoutierViewSet, TronconRoutierViewSet

app_name = "reseau"

router = DefaultRouter()
router.register("points", PointRoutierViewSet, basename="point")
router.register("troncons", TronconRoutierViewSet, basename="troncon")

urlpatterns = [path("", include(router.urls))]