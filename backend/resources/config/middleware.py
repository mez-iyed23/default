"""CORS minimal pour le frontend Vite (aucune dépendance externe).

Le frontend P4 tourne sur ``http://127.0.0.1:5173`` et appelle l'API sur
``http://127.0.0.1:8000`` : sans en-têtes CORS, le navigateur bloque toutes les
requêtes, y compris les pré-vols ``OPTIONS`` des requêtes mutantes et du dépôt
multipart.

Seules les origines explicitement autorisées (``CORS_ALLOWED_ORIGINS``) sont
acceptées ; l'origine est renvoyée telle quelle, jamais ``*``, afin que les
cookies de session et le jeton CSRF continuent de fonctionner.
"""

from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import patch_vary_headers

METHODES = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
ENTETES = "Authorization, Content-Type, X-CSRFToken, Accept, Origin, X-Requested-With"


class CorsMiddleware:
    """Répond aux pré-vols et ajoute les en-têtes CORS aux origines autorisées."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origine = request.headers.get("Origin", "")
        autorisee = bool(origine) and origine in getattr(
            settings, "CORS_ALLOWED_ORIGINS", ()
        )
        preflight = request.method == "OPTIONS" and bool(
            request.headers.get("Access-Control-Request-Method")
        )

        if preflight:
            reponse = HttpResponse(status=204)
        else:
            reponse = self.get_response(request)

        if autorisee:
            self._ajouter_entetes(reponse, origine, preflight)
        return reponse

    @staticmethod
    def _ajouter_entetes(reponse, origine, preflight):
        reponse["Access-Control-Allow-Origin"] = origine
        reponse["Access-Control-Allow-Credentials"] = "true"
        patch_vary_headers(reponse, ("Origin",))
        if preflight:
            reponse["Access-Control-Allow-Methods"] = METHODES
            reponse["Access-Control-Allow-Headers"] = ENTETES
            reponse["Access-Control-Max-Age"] = "600"
        else:
            reponse["Access-Control-Expose-Headers"] = "Content-Disposition"
