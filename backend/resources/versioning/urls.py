from django.urls import path

from .views import (
    ResourceStatsView,
    ResourceVersionDownloadView,
    ResourceVersionListCreateView,
)

urlpatterns = [
    path(
        "resources/<int:pk>/versions/",
        ResourceVersionListCreateView.as_view(),
        name="resource-versions",
    ),
    path(
        "resources/<int:pk>/versions/<int:version_number>/download/",
        ResourceVersionDownloadView.as_view(),
        name="resource-version-download",
    ),
    # Deux alias : « stats/ » (interne) et « statistiques/ » (contrat frontend).
    path("resources/<int:pk>/stats/", ResourceStatsView.as_view(), name="resource-stats"),
    path(
        "resources/<int:pk>/statistiques/",
        ResourceStatsView.as_view(),
        name="resource-statistiques",
    ),
]
