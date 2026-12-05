"""Routes d'autorisation (montées sous ``/api/v1/``)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import RoleViewSet, UserRoleViewSet

app_name = "authorization"

router = DefaultRouter()
router.register("roles", RoleViewSet, basename="role")
router.register("role-grants", UserRoleViewSet, basename="role-grant")

urlpatterns = [path("", include(router.urls))]
