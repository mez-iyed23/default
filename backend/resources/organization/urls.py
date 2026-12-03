from rest_framework.routers import SimpleRouter

from .views import ModuleViewSet, NiveauViewSet, ResourceCategoryViewSet, SpecialiteViewSet

router = SimpleRouter()
router.register("specialites", SpecialiteViewSet, basename="specialite")
router.register("niveaux", NiveauViewSet, basename="niveau")
router.register("modules", ModuleViewSet, basename="module")
router.register("categories", ResourceCategoryViewSet, basename="categorie")

urlpatterns = router.urls
