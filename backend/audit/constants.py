"""Actions auditables.

Les valeurs sont des chaînes stables de la forme ``domaine.action``. Elles sont
stockées telles quelles : ne jamais les renommer sans migration de données.
"""

from __future__ import annotations

__all__ = ["AuditAction", "AuditTargetType"]


class AuditAction:
    """Catalogue des actions journalisées."""

    # Authentification
    AUTH_LOGIN = "auth.login"
    AUTH_LOGIN_FAILED = "auth.login_failed"
    AUTH_LOGOUT = "auth.logout"
    AUTH_PASSWORD_CHANGED = "auth.password_changed"

    # Comptes
    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DEACTIVATED = "user.deactivated"

    # Autorisation
    ROLE_SEEDED = "role.seeded"
    ROLE_ASSIGNED = "role.assigned"
    ROLE_REVOKED = "role.revoked"

    # Structure académique
    ACADEMIC_CREATED = "academic.created"
    ACADEMIC_UPDATED = "academic.updated"
    ACADEMIC_DELETED = "academic.deleted"
    ENROLLMENT_CREATED = "enrollment.created"
    TEACHING_ASSIGNED = "teaching.assigned"

    # Intégrations
    INTEGRATION_CALL = "integration.call"
    INTEGRATION_SYNC = "integration.sync"

    # Workflows
    WORKFLOW_SUBMITTED = "workflow.submitted"
    WORKFLOW_APPROVED = "workflow.approved"
    WORKFLOW_REJECTED = "workflow.rejected"
    WORKFLOW_CANCELLED = "workflow.cancelled"


class AuditTargetType:
    """Types de cible fréquemment utilisés (libre, non contraint)."""

    USER = "authentication.user"
    ROLE = "authorization.role"
    ROLE_GRANT = "authorization.userrole"
    FACULTY = "academic_structure.faculty"
    DEPARTMENT = "academic_structure.department"
    PROGRAM = "academic_structure.program"
    MODULE = "academic_structure.module"
    ENROLLMENT = "academic_structure.studentenrollment"
    WORKFLOW = "workflows.workflowrequest"
    INTEGRATION = "integrations.progres"
