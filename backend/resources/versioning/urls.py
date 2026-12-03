from django.urls import path

from .views import ResourceVersionDownloadView, ResourceVersionListCreateView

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
]
