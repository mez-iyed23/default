"""Création et lecture des notifications.

Toute création passe par ``notify`` (ou ``notify_many``) pour garder une seule
porte d'entrée, testable et réutilisable par les autres modules.
"""

from __future__ import annotations

import logging
from typing import Iterable

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from core.exceptions import ValidationError

from .models import Notification

logger = logging.getLogger("r2.notifications")

__all__ = [
    "mark_all_read",
    "mark_read",
    "notify",
    "notify_many",
    "unread_count",
]


def notify(
    *,
    recipient,
    title: str,
    message: str,
    category: str = Notification.Category.SYSTEME,
    level: str = Notification.Level.INFO,
    target_type: str = "",
    target_id: str = "",
    payload: dict | None = None,
    dedup_key: str = "",
) -> tuple[Notification, bool]:
    """Crée une notification (ou retourne l'existante si ``dedup_key`` matche).

    Retourne ``(notification, created)``.
    """
    if recipient is None or not getattr(recipient, "pk", None):
        raise ValidationError("Un destinataire valide est obligatoire.")
    if not title or not message:
        raise ValidationError("Le titre et le message sont obligatoires.")

    if dedup_key:
        existing = Notification.objects.filter(
            recipient=recipient, dedup_key=dedup_key
        ).first()
        if existing is not None:
            return existing, False

    notification = Notification.objects.create(
        recipient=recipient,
        category=category,
        level=level,
        title=title[:150],
        message=message,
        target_type=target_type,
        target_id=str(target_id or ""),
        payload=payload or {},
        dedup_key=dedup_key,
    )
    _envoyer_email(notification)
    return notification, True


def _envoyer_email(notification: Notification) -> None:
    """Double la notification en app d'un email (best-effort).

    Ne doit jamais faire echouer la creation de la notification elle-meme :
    une erreur d'envoi (reseau, identifiants, etc.) est journalisee et avalee.
    """
    if not getattr(settings, "NOTIFY_BY_EMAIL", False):
        return
    destinataire = getattr(notification.recipient, "email", "") or ""
    if not destinataire or "@" not in destinataire:
        return
    try:
        send_mail(
            subject=f"[{settings.PROJECT_NAME}] {notification.title}",
            message=notification.message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[destinataire],
            fail_silently=False,
        )
    except Exception:  # noqa: BLE001 - l'email est un a-cote, jamais bloquant.
        logger.exception(
            "Echec d'envoi email pour la notification %s (destinataire %s).",
            notification.pk,
            destinataire,
        )


def notify_many(
    recipients: Iterable,
    *,
    title: str,
    message: str,
    **kwargs,
) -> list[Notification]:
    """Crée la même notification pour plusieurs destinataires."""
    created: list[Notification] = []
    seen: set = set()
    with transaction.atomic():
        for recipient in recipients:
            if recipient is None or recipient.pk in seen:
                continue
            seen.add(recipient.pk)
            notification, _ = notify(
                recipient=recipient, title=title, message=message, **kwargs
            )
            created.append(notification)
    return created


def mark_read(notification: Notification, when=None) -> Notification:
    """Marque une notification comme lue."""
    return notification.mark_read(when)


def mark_all_read(user, when=None) -> int:
    """Marque toutes les notifications non lues d'un utilisateur comme lues."""
    moment = when or timezone.now()
    return Notification.objects.filter(recipient=user, read_at__isnull=True).update(
        read_at=moment
    )


def unread_count(user) -> int:
    """Nombre de notifications non lues."""
    return Notification.objects.filter(recipient=user, read_at__isnull=True).count()
