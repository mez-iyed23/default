"""Routes de workflow (montées sous ``/api/v1/``)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import WorkflowRequestViewSet

app_name = "workflows"

router = DefaultRouter()
router.register("workflows", WorkflowRequestViewSet, basename="workflow")

urlpatterns = [path("", include(router.urls))]
