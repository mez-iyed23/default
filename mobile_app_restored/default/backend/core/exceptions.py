"""Exceptions métier et format d'erreur unique de l'API.

Toutes les erreurs renvoyées par l'API partagent la même enveloppe :

.. code-block:: json

    {
      "error": {
        "code": "permission_denied",
        "message": "Vous n'avez pas les droits nécessaires.",
        "details": null,
        "request_id": "3f0c..."
      }
    }

Cela évite au front de deviner la forme des erreurs selon l'endpoint.
"""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_handler

from core.context import get_request_id

__all__ = [
    "ConflictError",
    "DomainError",
    "ErrorCode",
    "IntegrationError",
    "NotFoundError",
    "PermissionDeniedError",
    "ValidationError",
    "build_error_payload",
    "drf_exception_handler",
]

logger = logging.getLogger("r2.api")


class ErrorCode:
    """Codes d'erreur stables exposés au front."""

    VALIDATION = "validation_error"
    NOT_AUTHENTICATED = "not_authenticated"
    PERMISSION_DENIED = "permission_denied"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    CONFLICT = "conflict"
    THROTTLED = "throttled"
    INTEGRATION = "integration_error"
    SERVER = "server_error"


class DomainError(Exception):
    """Erreur métier connue, traduite en réponse HTTP propre."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "domain_error"
    default_message: str = "La requête n'a pas pu être traitée."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: Any = None,
        status_code: int | None = None,
    ) -> None:
        self.message = message or self.default_message
        if code:
            self.code = code
        self.details = details
        if status_code:
            self.status_code = status_code
        super().__init__(self.message)

    def as_payload(self, request_id: str | None = None) -> dict[str, Any]:
        return build_error_payload(
            self.code, self.message, self.details, request_id=request_id
        )


class ValidationError(DomainError):
    """Données invalides (400)."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = ErrorCode.VALIDATION
    default_message = "Les données fournies sont invalides."


class NotFoundError(DomainError):
    """Ressource inexistante (404)."""

    status_code = status.HTTP_404_NOT_FOUND
    code = ErrorCode.NOT_FOUND
    default_message = "Ressource introuvable."


class PermissionDeniedError(DomainError):
    """Action interdite pour l'utilisateur courant (403)."""

    status_code = status.HTTP_403_FORBIDDEN
    code = ErrorCode.PERMISSION_DENIED
    default_message = "Vous n'avez pas les droits nécessaires pour cette action."


class ConflictError(DomainError):
    """Conflit d'état ou de doublon (409)."""

    status_code = status.HTTP_409_CONFLICT
    code = ErrorCode.CONFLICT
    default_message = "L'opération entre en conflit avec l'état actuel."


class IntegrationError(DomainError):
    """Échec d'un appel à un service externe (502 par défaut)."""

    status_code = status.HTTP_502_BAD_GATEWAY
    code = ErrorCode.INTEGRATION
    default_message = "Le service externe n'a pas pu être interrogé."


_STATUS_TO_CODE = {
    status.HTTP_400_BAD_REQUEST: ErrorCode.VALIDATION,
    status.HTTP_401_UNAUTHORIZED: ErrorCode.NOT_AUTHENTICATED,
    status.HTTP_403_FORBIDDEN: ErrorCode.PERMISSION_DENIED,
    status.HTTP_404_NOT_FOUND: ErrorCode.NOT_FOUND,
    status.HTTP_405_METHOD_NOT_ALLOWED: ErrorCode.METHOD_NOT_ALLOWED,
    status.HTTP_409_CONFLICT: ErrorCode.CONFLICT,
    status.HTTP_429_TOO_MANY_REQUESTS: ErrorCode.THROTTLED,
}


def build_error_payload(
    code: str,
    message: str,
    details: Any = None,
    *,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Construit l'enveloppe d'erreur normalisée."""
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id or get_request_id(),
        }
    }


def _extract_message(data: Any) -> str:
    """Extrait un message lisible depuis ``response.data`` de DRF."""
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, str):
            return detail
        if detail is not None:
            return str(detail)
        if "non_field_errors" in data:
            errors = data["non_field_errors"]
            if isinstance(errors, (list, tuple)) and errors:
                return str(errors[0])
        return "Les données fournies sont invalides."
    if isinstance(data, (list, tuple)) and data:
        return str(data[0])
    return str(data) if data else "La requête n'a pas pu être traitée."


def drf_exception_handler(exc, context):
    """Gestionnaire d'exception global de l'API."""
    request = context.get("request") if context else None
    request_id = (
        getattr(request, "request_id", None) or get_request_id()
    )

    if isinstance(exc, DomainError):
        logger.warning(
            "Erreur métier %s sur %s : %s",
            exc.code,
            getattr(request, "path", "-"),
            exc.message,
        )
        return Response(exc.as_payload(request_id), status=exc.status_code)

    response = drf_default_handler(exc, context)
    if response is None:
        # Exception non gérée : on loggue la trace complète et on ne renvoie
        # jamais de détail technique au client.
        logger.exception("Erreur non gérée sur %s", getattr(request, "path", "-"))
        return Response(
            build_error_payload(
                ErrorCode.SERVER,
                "Une erreur interne est survenue.",
                request_id=request_id,
            ),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = _STATUS_TO_CODE.get(response.status_code, ErrorCode.VALIDATION)
    data = response.data
    details = None
    if isinstance(data, dict) and set(data.keys()) != {"detail"}:
        details = data
    elif isinstance(data, list):
        details = data

    payload = build_error_payload(
        code, _extract_message(data), details, request_id=request_id
    )
    response.data = payload
    return response
