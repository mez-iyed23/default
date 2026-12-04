"""Routage de test : P3 monte sous ``/api/v1/attendance/`` + routes du socle.

Ce module ne remplace pas la configuration partagee : il sert uniquement a
verifier l'integration dans l'arborescence reelle ``config.urls``.
"""
from django.urls import include, path

from config import urls as project_urls

# Le socle monte deja ``attendance`` sous ``/api/attendance/`` ; on l'ecarte ici
# pour eviter un namespace duplique et tester le prefixe conventionnel P1.
_SHARED = [
    route
    for route in project_urls.urlpatterns
    if str(getattr(route, "pattern", "")) != "api/attendance/"
]

urlpatterns = [
    path("api/v1/attendance/", include("attendance.urls")),
    *_SHARED,
]
