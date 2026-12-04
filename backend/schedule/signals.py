"""Raccordement au circuit de validation P1 (sans modifier ``workflows``)."""
from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver

from workflows.models import WorkflowRequest


@receiver(post_save, sender=WorkflowRequest, dispatch_uid="schedule_publication_decision")
def on_workflow_saved(sender, instance: WorkflowRequest, created: bool, **kwargs) -> None:
    if created or instance.request_type != WorkflowRequest.Type.SCHEDULE_PUBLICATION:
        return
    if instance.status == WorkflowRequest.Status.SUBMITTED:
        return
    from .publication.services import apply_workflow_decision

    apply_workflow_decision(instance)
