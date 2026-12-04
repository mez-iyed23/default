"""Provisionnement des étudiants depuis PROGRES.

Règles appliquées :

* l'identité provient exclusivement de ``progres_id`` (jamais du nom) ;
* l'opération est **idempotente** : la relancer ne crée pas de doublon ;
* un matricule déjà utilisé par un autre compte est un conflit signalé, pas
  une fusion silencieuse ;
* chaque étudiant provisionné reçoit le rôle A1 s'il ne l'a pas déjà ;
* un compte provisionné n'a pas de mot de passe utilisable : il doit passer
  par la procédure de réinitialisation.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db import transaction

from audit.constants import AuditAction
from audit.services import log_event
from authorization.services import assign_role
from core.exceptions import IntegrationError
from core.logutils import get_logger

from .models import IntegrationProvider
from .progres.client import parse_student
from .services import get_client

__all__ = ["sync_students_from_progres"]

User = get_user_model()
logger = get_logger("integrations.sync")

STUDENT_ROLE = "A1"


def _unique_email(email: str | None, *, exclude_pk: int | None = None) -> str | None:
    """Retourne un e-mail utilisable, ou ``None`` s'il est déjà pris."""
    if not email:
        return None
    queryset = User.objects.filter(email__iexact=email)
    if exclude_pk is not None:
        queryset = queryset.exclude(pk=exclude_pk)
    return None if queryset.exists() else email


@transaction.atomic
def _upsert_student(raw: dict, *, actor=None) -> str:
    """Crée ou met à jour un étudiant. Retourne ``created|updated|unchanged``."""
    student = parse_student(raw)
    existing = User.objects.filter(progres_id=student["progres_id"]).first()

    if existing is None:
        conflict = User.objects.filter(
            matricule__iexact=student["matricule"]
        ).first()
        if conflict is not None:
            raise IntegrationError(
                "Matricule déjà utilisé par un compte non rattaché à PROGRES.",
                details={
                    "matricule": student["matricule"],
                    "progres_id": student["progres_id"],
                },
            )
        user = User(
            matricule=student["matricule"],
            progres_id=student["progres_id"],
            first_name=student["first_name"],
            last_name=student["last_name"],
            email=_unique_email(student["email"]),
            source=User.Source.PROGRES,
        )
        # Aucun mot de passe : le compte ne peut pas se connecter tant qu'une
        # réinitialisation n'a pas eu lieu.
        user.set_unusable_password()
        user.save()
        assign_role(
            user,
            STUDENT_ROLE,
            actor=actor,
            reason="Provisionnement PROGRES",
        )
        return "created"

    changed_fields: list[str] = []
    for field in ("first_name", "last_name"):
        if getattr(existing, field) != student[field]:
            setattr(existing, field, student[field])
            changed_fields.append(field)

    desired_email = _unique_email(student["email"], exclude_pk=existing.pk)
    if desired_email and existing.email != desired_email:
        existing.email = desired_email
        changed_fields.append("email")

    if existing.source != User.Source.PROGRES:
        existing.source = User.Source.PROGRES
        changed_fields.append("source")

    from django.utils import timezone

    existing.last_synced_at = timezone.now()
    changed_fields.append("last_synced_at")

    existing.save(update_fields=[*changed_fields, "updated_at"])

    # Le rôle A1 est garanti même pour un compte créé manuellement.
    assign_role(
        existing,
        STUDENT_ROLE,
        actor=actor,
        reason="Provisionnement PROGRES",
    )

    identity_changed = [field for field in changed_fields if field != "last_synced_at"]
    return "updated" if identity_changed else "unchanged"


def sync_students_from_progres(
    *,
    actor=None,
    request=None,
    program_code: str | None = None,
    dry_run: bool = False,
    max_pages: int = 20,
) -> dict:
    """Synchronise les étudiants PROGRES vers les comptes locaux.

    Retourne un dictionnaire de compteurs :

    ``created``, ``updated``, ``unchanged``, ``failed``, ``pages``,
    ``students_seen``, ``errors``.
    """
    client = get_client(IntegrationProvider.PROGRES)
    counters: dict = {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
        "failed": 0,
        "pages": 0,
        "students_seen": 0,
        "errors": [],
        "dry_run": dry_run,
        "program_code": program_code,
    }

    page = 1
    while page <= max_pages:
        data = client.list_students(page=page, program_code=program_code)
        counters["pages"] += 1
        items = data.get("items") or []
        if not items:
            break

        for raw in items:
            counters["students_seen"] += 1
            try:
                if dry_run:
                    # En simulation, on valide seulement les fiches.
                    parse_student(raw)
                    outcome = "unchanged"
                else:
                    outcome = _upsert_student(raw, actor=actor)
            except IntegrationError as exc:
                counters["failed"] += 1
                counters["errors"].append(
                    {
                        "progres_id": (raw or {}).get("progres_id"),
                        "message": str(exc),
                    }
                )
                logger.warning(
                    "Étudiant PROGRES ignoré (%s) : %s",
                    (raw or {}).get("progres_id"),
                    exc,
                )
                continue
            counters[outcome] += 1

        if not data.get("has_next"):
            break
        page += 1

    log_event(
        action=AuditAction.INTEGRATION_SYNC,
        actor=actor,
        after={
            key: value
            for key, value in counters.items()
            if key not in {"errors", "dry_run", "program_code"}
        },
        metadata={
            "provider": IntegrationProvider.PROGRES,
            "dry_run": dry_run,
            "program_code": program_code,
            "errors": counters["errors"][:20],
        },
        request=request,
    )
    return counters
