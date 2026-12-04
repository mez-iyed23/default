"""Routage racine du projet.

Organisation des URL :

* ``/admin/``            : administration Django (outil interne) ;
* ``/api/v1/health/``    : sonde de disponibilité ;
* ``/api/v1/auth/``      : authentification et comptes ;
* ``/api/v1/``           : ressources du socle partagé ;
* ``/api/schema/``       : schéma OpenAPI + documentation Swagger.
"""

from importlib.util import find_spec

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core.views import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", HealthCheckView.as_view(), name="health"),
    path("api/v1/auth/", include("authentication.urls")),
    path("api/v1/", include("authorization.urls")),
    path("api/v1/", include("academic_structure.urls")),
    path("api/v1/", include("audit.urls")),
    path("api/v1/", include("notifications.urls")),
    path("api/v1/", include("integrations.urls")),
    path("api/v1/", include("workflows.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

if find_spec("attendance") is not None:
    urlpatterns.append(path("api/v1/attendance/", include("attendance.urls")))
if find_spec("schedule") is not None:
    urlpatterns.append(path("api/v1/schedule/", include("schedule.urls")))
