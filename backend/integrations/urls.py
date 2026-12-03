"""Routes d'intégration (montées sous ``/api/v1/``)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import IntegrationHealthView, IntegrationLogViewSet, ProgresSyncView

app_name = "integrations"

router = DefaultRouter()
router.register("integrations/logs", IntegrationLogViewSet, basename="integration-log")

urlpatterns = [
    path(
        "integrations/progres/sync/",
        ProgresSyncView.as_view(),
        name="progres-sync",
    ),
    path(
        "integrations/health/",
        IntegrationHealthView.as_view(),
        name="integration-health",
    ),
    path("", include(router.urls)),
]
