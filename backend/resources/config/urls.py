"""Routage racine du backend P4 — M3.

Les fichiers déposés ne sont jamais servis directement depuis MEDIA_ROOT :
le seul accès passe par l'endpoint de téléchargement authentifié, qui applique
le contrôle d'accès par module (R-03).
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("rest_framework.urls")),
    path("api/organization/", include("organization.urls")),
    path("api/", include("uploads.urls")),
    path("api/", include("versioning.urls")),
    path("api/", include("forum.urls")),
]
