"""Briques communes aux intégrations.

Trois niveaux :

* ``BaseTransport`` : envoie une requête (mock en mémoire ou HTTP réel) ;
* ``BaseIntegrationClient`` : valide, journalise, gère les erreurs et les
  tentatives ;
* les clients concrets (``ProgresClient``, ``R13Client``) exposent les
  opérations métier.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

from core.context import get_request_id
from core.exceptions import IntegrationError
from core.logutils import get_logger
from core.utils import redact

from .models import IntegrationLog, IntegrationStatus

__all__ = [
    "BaseIntegrationClient",
    "BaseTransport",
    "HttpTransport",
    "IntegrationTransportError",
    "MockTransport",
]

logger = get_logger("integrations")


class IntegrationTransportError(Exception):
    """Échec de transport (réseau, timeout, réponse inexploitable)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "transport_error",
        status: int | None = None,
        retryable: bool = True,
        payload: Any = None,
    ) -> None:
        self.code = code
        self.status = status
        self.retryable = retryable
        self.payload = payload
        super().__init__(message)


class BaseTransport:
    """Interface d'envoi d'une requête vers un fournisseur."""

    def send(
        self,
        *,
        provider: str,
        operation: str,
        payload: dict,
        method: str = "POST",
        timeout: int = 10,
    ) -> tuple[dict, int]:
        raise NotImplementedError


class MockTransport(BaseTransport):
    """Transport simulé : appelle les gestionnaires de ``backend/mocks``."""

    def send(self, *, provider, operation, payload, method="POST", timeout=10):
        from mocks import dispatch

        try:
            data = dispatch(provider, operation, payload, method=method)
        except LookupError as exc:
            # Opération inconnue ou enregistrement absent : 404 non réessayable.
            raise IntegrationTransportError(
                str(exc), code="not_found", status=404, retryable=False
            ) from exc
        except ValueError as exc:
            raise IntegrationTransportError(
                str(exc), code="invalid_request", status=400, retryable=False
            ) from exc
        return data, 200


class HttpTransport(BaseTransport):
    """Transport HTTP réel (utilisé si ``INTEGRATIONS_MODE=http``).

    Aucun appel réseau n'est effectué dans ce projet : les URL et clés sont
    vides par défaut et il n'existe pas de service externe réel à joindre.
    """

    def _base_url(self, provider: str) -> str:
        config = getattr(settings, provider.upper(), {}) or {}
        base_url = config.get("BASE_URL") or ""
        if not base_url:
            raise IntegrationTransportError(
                f"Aucune URL configurée pour le fournisseur « {provider} ».",
                code="not_configured",
                retryable=False,
            )
        return base_url.rstrip("/")

    def send(self, *, provider, operation, payload, method="POST", timeout=10):
        url = f"{self._base_url(provider)}/{operation.replace('.', '/')}"
        body = json.dumps(payload or {}).encode("utf-8") if method.upper() != "GET" else None
        request = urllib.request.Request(url=url, data=body, method=method.upper())
        request.add_header("Content-Type", "application/json")
        request.add_header("Accept", "application/json")
        api_key = (getattr(settings, provider.upper(), {}) or {}).get("API_KEY")
        if api_key:
            request.add_header("X-API-Key", api_key)

        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
                raw = response.read().decode("utf-8") or "{}"
                status = response.status
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace")
            raise IntegrationTransportError(
                f"Erreur HTTP {exc.code} du fournisseur « {provider} ».",
                code="http_error",
                status=exc.code,
                retryable=exc.code >= 500,
                payload=raw[:2000],
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise IntegrationTransportError(
                f"Service « {provider} » injoignable : {type(exc).__name__}.",
                code="connection_error",
            ) from exc

        try:
            return json.loads(raw), status
        except json.JSONDecodeError as exc:
            raise IntegrationTransportError(
                f"Réponse non JSON du fournisseur « {provider} ».",
                code="invalid_response",
                status=status,
            ) from exc


class BaseIntegrationClient:
    """Client d'intégration : journalisation et gestion d'erreurs communes."""

    provider: str = ""

    def __init__(self, transport: BaseTransport | None = None) -> None:
        mode = getattr(settings, "INTEGRATIONS_MODE", "mock")
        self.transport = transport or (
            MockTransport() if mode == "mock" else HttpTransport()
        )
        self.timeout = getattr(settings, "INTEGRATIONS_TIMEOUT", 10)
        self.max_attempts = max(1, getattr(settings, "INTEGRATIONS_MAX_ATTEMPTS", 2))

    # -- Appel --------------------------------------------------------------
    def call(
        self,
        operation: str,
        payload: dict | None = None,
        *,
        method: str = "POST",
        external_id: str = "",
    ) -> dict:
        """Exécute une opération et retourne la réponse validée du fournisseur."""
        request_payload = payload or {}
        correlation_id = get_request_id()
        started = time.perf_counter()
        last_error: IntegrationTransportError | None = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                data, http_status = self.transport.send(
                    provider=self.provider,
                    operation=operation,
                    payload=request_payload,
                    method=method,
                    timeout=self.timeout,
                )
            except IntegrationTransportError as exc:
                last_error = exc
                if not exc.retryable or attempt == self.max_attempts:
                    break
                logger.warning(
                    "Tentative %s/%s échouée pour %s/%s : %s",
                    attempt,
                    self.max_attempts,
                    self.provider,
                    operation,
                    exc,
                )
                continue

            self._record(
                operation=operation,
                status=IntegrationStatus.SUCCESS,
                http_status=http_status,
                latency_ms=self._elapsed_ms(started),
                request_payload=request_payload,
                response_payload=data,
                external_id=external_id,
                correlation_id=correlation_id,
            )
            return data

        assert last_error is not None  # noqa: S101 - garanti par la boucle
        self._record(
            operation=operation,
            status=IntegrationStatus.FAILURE,
            http_status=last_error.status,
            latency_ms=self._elapsed_ms(started),
            request_payload=request_payload,
            response_payload=last_error.payload,
            error_code=last_error.code,
            error_message=str(last_error),
            external_id=external_id,
            correlation_id=correlation_id,
        )
        raise IntegrationError(
            f"L'appel « {self.provider}.{operation} » a échoué.",
            details={
                "provider": self.provider,
                "operation": operation,
                "error_code": last_error.code,
                "http_status": last_error.status,
            },
        ) from last_error

    # -- Journalisation -----------------------------------------------------
    @staticmethod
    def _elapsed_ms(started: float) -> int:
        return int((time.perf_counter() - started) * 1000)

    def _record(
        self,
        *,
        operation: str,
        status: str,
        http_status: int | None = None,
        latency_ms: int | None = None,
        request_payload: Any = None,
        response_payload: Any = None,
        error_code: str = "",
        error_message: str = "",
        external_id: str = "",
        correlation_id: str = "",
    ) -> None:
        """Écrit une ligne de journal sans jamais faire échouer l'appel."""
        try:
            IntegrationLog.objects.create(
                provider=self.provider,
                operation=operation,
                status=status,
                http_status=http_status,
                latency_ms=latency_ms,
                request_payload=redact(request_payload) if request_payload is not None else None,
                response_payload=redact(response_payload) if response_payload is not None else None,
                error_code=error_code,
                error_message=error_message[:2000],
                external_id=external_id[:128],
                correlation_id=correlation_id[:64],
            )
        except Exception:  # noqa: BLE001 - la journalisation ne doit pas bloquer
            logger.exception("Impossible d'enregistrer le journal d'intégration.")
