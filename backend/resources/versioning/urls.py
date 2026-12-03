from django.urls import path

from .views import ResourceVersionListCreateView

urlpatterns = [
    path(
        "resources/<int:pk>/versions/",
        ResourceVersionListCreateView.as_view(),
        name="resource-versions",
    ),
]
