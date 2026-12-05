"""Services de workflow : soumission, décision, annulation.

Chaque transition vérifie les droits, met à jour le statut sous verrou, écrit
une entrée d'audit et notifie le demandeur.
"""

from __future__ import annotations

from collections.abc import Callable

from django.db import transaction
from django.utils import timezone

from audit.constants import AuditAction
from audit.services import log_event
from authorization.services import active_grants, has_any_role
from core.exceptions import ConflictError, PermissionDeniedError, ValidationError
from notifications.services import notify

from .models import WorkflowRequest

__all__ = [
    "APPROVER_ROLES",
    "approver_roles_for",
    "approve_request",
    "cancel_request",
    "can_decide",
    "decision_scope",
    "register_scope_resolver",
    "reject_request",
    "submit_request",
]

#: Rôles autorisés à statuer, par type de demande. ``N3`` est toujours inclus.
APPROVER_ROLES: dict[str, tuple[str, ...]] = {
    WorkflowRequest.Type.REGISTRATION: ("N3",),
    WorkflowRequest.Type.MODULE_CREATION: ("N1", "N2", "N3"),
    WorkflowRequest.Type.SCHEDULE_PUBLICATION: ("N2", "N3"),
    WorkflowRequest.Type.RESOURCE_PUBLICATION: ("N2", "N3"),
    WorkflowRequest.Type.OTHER: ("N3",),
}


def approver_roles_for(request_type: str) -> tuple[str, ...]:
    """Rôles habilités pour un type de demande."""
    return APPROVER_ROLES.get(request_type, ("N3",))


#: Résolveurs de portée par type de demande, enregistrés par les modules
#: propriétaires de la cible (ex. M1 pour ``schedule_publication``). Un
#: résolveur renvoie ``{"faculty"|"department"|"program": objet}`` ou ``None``
#: si la cible est introuvable.
ScopeResolver = Callable[[WorkflowRequest], "dict | None"]
_SCOPE_RESOLVERS: dict[str, ScopeResolver] = {}

_UNRESOLVED = object()


def register_scope_resolver(request_type: str, resolver: ScopeResolver | None) -> None:
    """Déclare (ou retire, avec ``None``) la portée de décision d'un type de demande."""
    if resolver is None:
        _SCOPE_RESOLVERS.pop(request_type, None)
    else:
        _SCOPE_RESOLVERS[request_type] = resolver


def decision_scope(workflow: WorkflowRequest):
    """Portée exigée pour statuer.

    ``None`` : aucune portée déclarée (contrôle par rôle seul, comportement
    historique) ; ``_UNRESOLVED`` : portée déclarée mais cible introuvable.
    """
    resolver = _SCOPE_RESOLVERS.get(workflow.request_type)
    if resolver is None:
        return None
    scope = resolver(workflow)
    return scope if scope else _UNRESOLVED


def can_decide(user, workflow: WorkflowRequest) -> bool:
    """Vrai si l'utilisateur peut statuer sur cette demande.

    Le rôle doit être habilité pour le type de demande et, si le module
    propriétaire a déclaré une portée (faculté, département, parcours),
    l'attribution doit couvrir cette portée : un N2 d'une autre faculté ne peut
    pas valider la demande. Cible introuvable : seules les attributions
    globales (ex. N3) restent habilitées.
    """
    if workflow is None or not workflow.is_open:
        return False
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    roles = approver_roles_for(workflow.request_type)
    scope = decision_scope(workflow)
    if scope is None:
        return has_any_role(user, roles)
    if scope is _UNRESOLVED:
        return active_grants(user).filter(
            role__code__in=roles,
            faculty__isnull=True,
            department__isnull=True,
            program__isnull=True,
        ).exists()
    return has_any_role(user, roles, **scope)


def submit_request(
    *,
    actor,
    request_type: str,
    title: str,
    description: str = "",
    payload: dict | None = None,
    target_type: str = "",
    target_id: str = "",
    request=None,
) -> WorkflowRequest:
    """Crée une demande à l'état « soumis »."""
    if actor is None or not getattr(actor, "pk", None):
        raise ValidationError("Un auteur est obligatoire.")
    if request_type not in WorkflowRequest.Type.values:
        raise ValidationError(f"Type de demande inconnu : {request_type}.")
    if not (title or "").strip():
        raise ValidationError({"title": "Le titre est obligatoire."})
    if payload is not None and not isinstance(payload, dict):
        raise ValidationError({"payload": "Les données doivent être un objet JSON."})

    workflow = WorkflowRequest.objects.create(
        request_type=request_type,
        title=title.strip()[:200],
        description=description or "",
        payload=payload or {},
        status=WorkflowRequest.Status.SUBMITTED,
        submitted_by=actor,
        target_type=target_type or "",
        target_id=str(target_id or ""),
    )

    log_event(
        action=AuditAction.WORKFLOW_SUBMITTED,
        actor=actor,
        target=workflow,
        after={
            "request_type": request_type,
            "title": workflow.title,
            "status": workflow.status,
        },
        request=request,
    )

    # L'auteur reçoit une confirmation ; les approbateurs ne sont pas notifiés
    # nominativement (ils consultent la file d'attente de leur rôle).
    notify(
        recipient=actor,
        category="workflow",
        title="Demande enregistrée",
        message=f"Votre demande « {workflow.title} » a été soumise.",
        level="info",
        target_type="workflows.workflowrequest",
        target_id=str(workflow.pk),
        payload={"workflow_id": workflow.pk, "request_type": request_type},
        dedup_key=f"workflow-submitted-{workflow.pk}",
    )
    return workflow


def _decide(
    workflow: WorkflowRequest,
    *,
    actor,
    approve: bool,
    reason: str = "",
    request=None,
) -> WorkflowRequest:
    """Applique une décision sous verrou (évite la double validation)."""
    if actor is None or not getattr(actor, "pk", None):
        raise ValidationError("Un décideur est obligatoire.")

    with transaction.atomic():
        locked = WorkflowRequest.objects.select_for_update().get(pk=workflow.pk)
        if not locked.is_open:
            raise ConflictError(
                f"Cette demande est déjà traitée (statut « {locked.status} »)."
            )
        if not can_decide(actor, locked):
            raise PermissionDeniedError(
                "Votre rôle ne permet pas de statuer sur ce type de demande."
            )

        locked.status = (
            WorkflowRequest.Status.APPROVED
            if approve
            else WorkflowRequest.Status.REJECTED
        )
        locked.decided_by = actor
        locked.decided_at = timezone.now()
        locked.decision_reason = reason or ""
        locked.save(
            update_fields=[
                "status",
                "decided_by",
                "decided_at",
                "decision_reason",
                "updated_at",
            ]
        )

    log_event(
        action=(
            AuditAction.WORKFLOW_APPROVED if approve else AuditAction.WORKFLOW_REJECTED
        ),
        actor=actor,
        target=locked,
        before={"status": WorkflowRequest.Status.SUBMITTED},
        after={"status": locked.status, "decided_by": actor.matricule},
        reason=reason,
        request=request,
    )

    notify(
        recipient=locked.submitted_by,
        category="workflow",
        title="Demande approuvée" if approve else "Demande rejetée",
        message=(
            f"Votre demande « {locked.title} » a été "
            + ("approuvée." if approve else "rejetée.")
            + (f" Motif : {reason}" if reason else "")
        ),
        level="success" if approve else "warning",
        target_type="workflows.workflowrequest",
        target_id=str(locked.pk),
        payload={"workflow_id": locked.pk, "status": locked.status},
        dedup_key=f"workflow-decision-{locked.pk}",
    )
    return locked


def approve_request(workflow, *, actor, reason: str = "", request=None) -> WorkflowRequest:
    """Approuve une demande ouverte."""
    return _decide(workflow, actor=actor, approve=True, reason=reason, request=request)


def reject_request(workflow, *, actor, reason: str = "", request=None) -> WorkflowRequest:
    """Rejette une demande ouverte."""
    return _decide(workflow, actor=actor, approve=False, reason=reason, request=request)


def cancel_request(workflow, *, actor, reason: str = "", request=None) -> WorkflowRequest:
    """Annule une demande ouverte (auteur ou autorité supérieure)."""
    if actor is None or not getattr(actor, "pk", None):
        raise ValidationError("Un auteur est obligatoire.")

    with transaction.atomic():
        locked = WorkflowRequest.objects.select_for_update().get(pk=workflow.pk)
        if not locked.is_open:
            raise ConflictError(
                f"Cette demande est déjà traitée (statut « {locked.status} »)."
            )
        is_author = locked.submitted_by_id == actor.pk
        if not (is_author or actor.is_superuser or has_any_role(actor, ("N3",))):
            raise PermissionDeniedError(
                "Seul l'auteur (ou l'autorité supérieure) peut annuler cette demande."
            )
        locked.status = WorkflowRequest.Status.CANCELLED
        locked.decided_by = actor
        locked.decided_at = timezone.now()
        locked.decision_reason = reason or ""
        locked.save(
            update_fields=[
                "status",
                "decided_by",
                "decided_at",
                "decision_reason",
                "updated_at",
            ]
        )

    log_event(
        action=AuditAction.WORKFLOW_CANCELLED,
        actor=actor,
        target=locked,
        before={"status": WorkflowRequest.Status.SUBMITTED},
        after={"status": locked.status},
        reason=reason,
        request=request,
    )
    return locked
