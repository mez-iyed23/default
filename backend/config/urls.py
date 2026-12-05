"""Routage racine du projet.

Organisation des URL :

* ``/admin/``            : administration Django (outil interne) ;
* ``/api/v1/health/``    : sonde de disponibilité ;
* ``/api/v1/auth/``      : authentification et comptes ;
* ``/api/v1/``           : ressources du socle partagé ;
* ``/api/schema/``       : schéma OpenAPI + documentation Swagger.
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core.views import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", HealthCheckView.as_view(), name="health"),
    path("api/v1/auth/", include("authentication.urls")),
    # API dédiée à l'application mobile Flutter (profil, EDT filtré, ressources).
    path("api/v1/mobile/", include("mobile_api.urls")),
    path("api/v1/", include("authorization.urls")),
    path("api/v1/", include("academic_structure.urls")),
    path("api/v1/", include("audit.urls")),
    path("api/v1/", include("notifications.urls")),
    path("api/v1/", include("integrations.urls")),
    path("api/v1/", include("workflows.urls")),
    # M3 — ressources pedagogiques
    path("api/v1/", include("organization.urls")),
    path("api/v1/", include("uploads.urls")),
    path("api/v1/", include("versioning.urls")),
    path("api/v1/", include("forum.urls")),
    # M1 — emploi du temps (systeme unique)
    path("api/v1/schedule/", include("schedule.urls")),
    # M0 — fiches de voeux et affectation des charges
    path("api/v1/charges/", include("charges.urls")),
    # M2 — presences (chemin canonique + alias historique du frontend)
    path("api/v1/presences/", include("attendance.urls")),
    path(
        "api/v1/attendance/",
        include(("attendance.urls", "attendance"), namespace="attendance-alias"),
    ),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]
