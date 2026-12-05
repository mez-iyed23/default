"""Services d'autorisation : point d'entrée unique pour les rôles.

Les modules métier ne doivent jamais lire ``UserRole`` directement pour décider
d'un accès : ils appellent les fonctions de ce module (ou les classes de
``authorization.permissions``).
"""

from __future__ import annotations

from typing import Iterable, Sequence

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from audit.constants import AuditAction
from audit.services import log_event
from core.exceptions import NotFoundError, PermissionDeniedError, ValidationError

from .models import Role, UserRole

__all__ = [
    "DEFAULT_ROLES",
    "ROLE_ORDER",
    "active_grants",
    "assign_role",
    "can_manage_role_assignments",
    "can_manage_users",
    "ensure_default_roles",
    "grantable_roles",
    "has_any_role",
    "has_scope",
    "permissions_for",
    "revoke_role",
    "role_codes_for",
]

#: Référentiel des rôles. Les codes sont stables : ils sont utilisés par les
#: permissions et l'audit, contrairement aux libellés qui peuvent évoluer.
DEFAULT_ROLES: tuple[tuple[str, str, int, str], ...] = (
    ("A1", "A1 — Étudiant", 10, "Consultation de son parcours et de ses données."),
    ("A2", "A2 — Enseignant", 20, "Gestion de ses modules : séances, assiduité, ressources."),
    ("A3", "A3 — Appui technique (ATS)", 30, "Support technique et opérationnel."),
    ("N1", "N1 — Département", 40, "Pilotage d'un département."),
    ("N2", "N2 — Faculté", 50, "Pilotage d'une faculté."),
    ("N3", "N3 — Rectorat", 60, "Autorité supérieure : rôles, permissions, comptes."),
)

ROLE_ORDER: dict[str, int] = {code: level for code, _, level, _ in DEFAULT_ROLES}

TOP_AUTHORITY_CODE = "N3"


# ---------------------------------------------------------------------------
# Référentiel
# ---------------------------------------------------------------------------
def ensure_default_roles() -> dict[str, Role]:
    """Crée les rôles manquants et retourne ``{code: Role}``.

    Idempotent : les libellés déjà personnalisés ne sont pas écrasés.
    """
    roles: dict[str, Role] = {}
    for code, label, level, description in DEFAULT_ROLES:
        role, created = Role.objects.get_or_create(
            code=code,
            defaults={
                "label": label,
                "authority_level": level,
                "description": description,
                "is_assignable": True,
            },
        )
        roles[code] = role
        if created:
            log_event(
                action=AuditAction.ROLE_SEEDED,
                target=role,
                after={"code": code, "label": label},
                metadata={"source": "ensure_default_roles"},
            )
    return roles


# ---------------------------------------------------------------------------
# Lecture des rôles effectifs
# ---------------------------------------------------------------------------
def active_grants(user, at=None) -> QuerySet[UserRole]:
    """Attributions actives (non expirées) d'un utilisateur."""
    if user is None or not getattr(user, "is_authenticated", False):
        return UserRole.objects.none()
    moment = at or timezone.now()
    return (
        UserRole.objects.filter(user=user, is_active=True)
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=moment))
        .select_related("role", "faculty", "department", "program")
    )


def role_codes_for(user, at=None) -> set[str]:
    """Codes des rôles effectifs.

    Un superutilisateur est traité comme l'autorité suprême : tous les codes
    sont retournés, ce qui garde un front cohérent. Les décisions d'accès
    reposent néanmoins sur ``has_any_role``, pas sur cette liste seule.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    if getattr(user, "is_superuser", False):
        return set(Role.Code.values)
    return set(
        active_grants(user, at=at).values_list("role__code", flat=True)
    )


def _normalize_codes(codes: Iterable[str] | str) -> tuple[str, ...]:
    if isinstance(codes, str):
        return (codes.upper(),)
    return tuple(str(code).upper() for code in codes)


def _scope_query(*, faculty=None, department=None, program=None) -> Q:
    """Construit le filtre de portée : global, ou correspondance explicite.

    Une attribution au niveau faculté couvre les départements et parcours de
    cette faculté ; une attribution au niveau département couvre ses parcours.
    Les parents manquants sont déduits (un parcours implique son département et
    sa faculté), sinon une question portant sur un département ne verrait pas
    une attribution accordée au niveau de sa faculté.
    """
    query = Q(faculty__isnull=True, department__isnull=True, program__isnull=True)

    if program is not None:
        query |= Q(program=program)
        if department is None:
            department = program.department
    if department is not None:
        query |= Q(department=department)
        if faculty is None:
            faculty = department.faculty
    if faculty is not None:
        query |= Q(faculty=faculty)

    return query


def has_any_role(
    user,
    codes: Sequence[str] | str,
    *,
    faculty=None,
    department=None,
    program=None,
    at=None,
) -> bool:
    """Vrai si l'utilisateur détient un des rôles, dans la portée demandée."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not getattr(user, "is_active", True):
        return False
    if getattr(user, "is_superuser", False):
        return True

    normalized = _normalize_codes(codes)
    if not normalized:
        return False

    queryset = active_grants(user, at=at).filter(role__code__in=normalized)
    if faculty is None and department is None and program is None:
        return queryset.exists()
    return queryset.filter(
        _scope_query(faculty=faculty, department=department, program=program)
    ).exists()


def has_scope(user, code: str, *, faculty=None, department=None, program=None) -> bool:
    """Alias lisible de ``has_any_role`` pour un seul code."""
    return has_any_role(user, (code,), faculty=faculty, department=department, program=program)


def permissions_for(user) -> set[str]:
    """Permissions Django effectives (``app_label.codename``)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    if getattr(user, "is_superuser", False):
        from django.contrib.auth.models import Permission

        return {
            f"{item.content_type.app_label}.{item.codename}"
            for item in Permission.objects.select_related("content_type")
        }

    moment = timezone.now()
    roles = (
        Role.objects.filter(grants__user=user, grants__is_active=True)
        .filter(Q(grants__expires_at__isnull=True) | Q(grants__expires_at__gt=moment))
        .prefetch_related("permissions__content_type")
        .distinct()
    )
    permissions: set[str] = {
        f"{perm.content_type.app_label}.{perm.codename}"
        for role in roles
        for perm in role.permissions.all()
    }
    # Permissions accordées directement à l'utilisateur (cas admin technique).
    permissions.update(
        f"{perm.content_type.app_label}.{perm.codename}"
        for perm in user.user_permissions.select_related("content_type")
    )
    return permissions


# ---------------------------------------------------------------------------
# Capacités d'administration
# ---------------------------------------------------------------------------
def can_manage_role_assignments(user) -> bool:
    """Seule l'autorité supérieure (N3) peut attribuer ou retirer des rôles."""
    return bool(
        user
        and getattr(user, "is_authenticated", False)
        and (
            getattr(user, "is_superuser", False)
            or has_any_role(user, (TOP_AUTHORITY_CODE,))
        )
    )


def can_manage_users(user) -> bool:
    """Gestion des comptes (création, désactivation)."""
    return can_manage_role_assignments(user)


def grantable_roles(actor) -> QuerySet[Role]:
    """Rôles que ``actor`` est autorisé à attribuer."""
    if not can_manage_role_assignments(actor):
        return Role.objects.none()
    return Role.objects.filter(is_assignable=True)


# ---------------------------------------------------------------------------
# Écriture
# ---------------------------------------------------------------------------
def _validate_scope(*, faculty=None, department=None, program=None) -> None:
    if department is not None and faculty is not None:
        if department.faculty_id != faculty.pk:
            raise ValidationError(
                "Le département sélectionné n'appartient pas à cette faculté.",
                code="invalid_scope",
            )
    if program is not None:
        if department is not None and program.department_id != department.pk:
            raise ValidationError(
                "Le parcours sélectionné n'appartient pas à ce département.",
                code="invalid_scope",
            )
        if faculty is not None and program.department.faculty_id != faculty.pk:
            raise ValidationError(
                "Le parcours sélectionné n'appartient pas à cette faculté.",
                code="invalid_scope",
            )


def assign_role(
    user,
    role: Role | str,
    *,
    actor=None,
    faculty=None,
    department=None,
    program=None,
    expires_at=None,
    reason: str = "",
    request=None,
) -> tuple[UserRole, bool]:
    """Attribue un rôle à un utilisateur (idempotent).

    ``actor`` est l'auteur de l'action : s'il est fourni, il doit disposer de
    l'autorité supérieure. ``actor=None`` correspond à un traitement système
    explicite (provisioning, commande de gestion) ; l'audit l'enregistre comme
    tel, sans jamais laisser un utilisateur contourner le contrôle.
    """
    if isinstance(role, str):
        found = Role.objects.filter(code=role.upper()).first()
        if found is None:
            raise NotFoundError(f"Rôle inconnu : {role}.")
        role = found
    if role is None:
        raise ValidationError("Le rôle est obligatoire.")

    if actor is not None and not can_manage_role_assignments(actor):
        raise PermissionDeniedError(
            "Seule l'autorité supérieure (N3) peut attribuer un rôle."
        )
    if not role.is_assignable:
        raise ValidationError(f"Le rôle {role.code} n'est plus attribuable.")
    if user is None or not getattr(user, "pk", None):
        raise ValidationError("L'utilisateur cible est obligatoire.")

    _validate_scope(faculty=faculty, department=department, program=program)

    with transaction.atomic():
        grant, created = UserRole.objects.get_or_create(
            user=user,
            role=role,
            faculty=faculty,
            department=department,
            program=program,
            defaults={
                "granted_by": actor,
                "expires_at": expires_at,
                "reason": reason,
                "is_active": True,
            },
        )
        reactivated = False
        if not created and not grant.is_active:
            grant.is_active = True
            grant.granted_by = actor
            grant.expires_at = expires_at
            grant.reason = reason
            grant.save(
                update_fields=[
                    "is_active",
                    "granted_by",
                    "expires_at",
                    "reason",
                    "updated_at",
                ]
            )
            reactivated = True

    if created or reactivated:
        event_action = AuditAction.ROLE_ASSIGNED
        log_event(
            action=event_action,
            actor=actor,
            target=grant,
            after={
                "user": user.matricule,
                "role": role.code,
                "scope": grant.scope_label,
                "expires_at": grant.expires_at,
            },
            reason=reason,
            metadata={"reactivated": reactivated},
            request=request,
        )
        _notify_role_change(user, role, granted=True, reason=reason)

    return grant, created


def revoke_role(grant: UserRole, *, actor=None, reason: str = "", request=None) -> UserRole:
    """Désactive une attribution de rôle (l'historique est conservé)."""
    if actor is not None and not can_manage_role_assignments(actor):
        raise PermissionDeniedError(
            "Seule l'autorité supérieure (N3) peut retirer un rôle."
        )
    if not grant.is_active:
        return grant

    grant.is_active = False
    grant.save(update_fields=["is_active", "updated_at"])
    log_event(
        action=AuditAction.ROLE_REVOKED,
        actor=actor,
        target=grant,
        before={"is_active": True},
        after={"is_active": False, "scope": grant.scope_label},
        reason=reason,
        request=request,
    )
    _notify_role_change(grant.user, grant.role, granted=False, reason=reason)
    return grant


def _notify_role_change(user, role: Role, *, granted: bool, reason: str = "") -> None:
    """Notifie l'utilisateur concerné par un changement de rôle."""
    from notifications.services import notify

    if granted:
        title = "Nouveau rôle attribué"
        message = f"Le rôle {role.code} ({role.label}) vous a été attribué."
    else:
        title = "Rôle retiré"
        message = f"Le rôle {role.code} ({role.label}) vous a été retiré."
    if reason:
        message = f"{message} Motif : {reason}"
    notify(
        recipient=user,
        category="autorisation",
        title=title,
        message=message,
        level="info" if granted else "warning",
        target_type="role",
        target_id=str(role.pk),
        payload={"role_code": role.code, "granted": granted},
    )
