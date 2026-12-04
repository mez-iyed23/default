"""Middleware du socle partagé."""

from __future__ import annotations

from core.context import (
    HEADER_NAME,
    new_request_id,
    reset_request_id,
    sanitize_request_id,
    set_request_id,
)

__all__ = ["RequestIDMiddleware"]


class RequestIDMiddleware:
    """Attribue un identifiant unique à chaque requête.

    L'identifiant entrant (``X-Request-ID``) est réutilisé s'il est valide, ce
    qui simplifie le suivi entre le front et le back. Il est ensuite exposé :

    * sur ``request.request_id`` ;
    * dans le contexte (logs, audit) ;
    * en en-tête de la réponse.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = sanitize_request_id(request.headers.get(HEADER_NAME))
        request_id = incoming or new_request_id()
        request.request_id = request_id

        token = set_request_id(request_id)
        try:
            response = self.get_response(request)
        finally:
            reset_request_id(token)

        response[HEADER_NAME] = request_id
        return response
