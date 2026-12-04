"""Routes de la taxonomie M3 (montees sous ``/api/v1/``)."""

from rest_framework.routers import SimpleRouter

from .views import ResourceCategoryViewSet

app_name = "organization"

router = SimpleRouter()
router.register("categories", ResourceCategoryViewSet, basename="categorie")

urlpatterns = router.urls
