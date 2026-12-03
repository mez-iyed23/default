from django.urls import path

from .views import (
    ResourceDetailView,
    ResourceEpinglageView,
    ResourceListView,
    ResourceUploadView,
)

urlpatterns = [
    path("resources/", ResourceListView.as_view(), name="resource-list"),
    path("resources/upload/", ResourceUploadView.as_view(), name="resource-upload"),
    path("resources/<int:pk>/", ResourceDetailView.as_view(), name="resource-detail"),
    path(
        "resources/<int:pk>/epingle/",
        ResourceEpinglageView.as_view(),
        name="resource-epingle",
    ),
]
