from django.apps import AppConfig


class ScheduleConfig(AppConfig):
    """M1 - Gestion de l'emploi du temps."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "schedule"
    label = "schedule"
    verbose_name = "Emploi du temps (M1)"

    def ready(self) -> None:
        # Publication pilotee par le circuit de validation P1 (workflows).
        from workflows.models import WorkflowRequest
        from workflows.services import register_scope_resolver

        from . import signals  # noqa: F401
        from .publication.services import publication_scope

        # Portee faculte/parcours pour toute decision P1 sur une publication.
        register_scope_resolver(WorkflowRequest.Type.SCHEDULE_PUBLICATION, publication_scope)
