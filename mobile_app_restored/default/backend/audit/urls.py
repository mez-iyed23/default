"""Routes d'audit (montées sous ``/api/v1/``)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AuditEventViewSet

app_name = "audit"

router = DefaultRouter()
router.register("audit/events", AuditEventViewSet, basename="audit-event")

urlpatterns = [path("", include(router.urls))]
