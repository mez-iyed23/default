"""Routage racine du backend P4.

Tout le périmètre est exposé sous ``/api/v1/`` : c'est la base d'URL du
frontend (``VITE_API_BASE_URL``). Les fichiers déposés ne sont jamais servis
depuis MEDIA_ROOT : le seul accès passe par l'endpoint de téléchargement
authentifié, qui applique le contrôle d'accès par module (R-03).
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("rest_framework.urls")),
    # Authentification du contrat frontend (/api/v1/auth/login|csrf|me|logout/).
    path("api/v1/auth/", include("access_control.auth_urls")),
    # M3 — taxonomie, ressources, versions, forum. Le contrat appelle les
    # modules et les catégories à la racine de l'API (/modules/, /categories/).
    path("api/v1/", include("organization.urls")),
    path("api/v1/", include("uploads.urls")),
    path("api/v1/", include("versioning.urls")),
    path("api/v1/", include("forum.urls")),
    # M1 — emploi du temps : routes principales et alias « timetable/ ».
    path("api/v1/timetable/", include("timetable.urls")),
    path("api/v1/", include("timetable.urls")),
]
