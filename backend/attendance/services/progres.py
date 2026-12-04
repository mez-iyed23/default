"""Synchronisation des absences finalisees vers PROGRES.

Point d'integration honnete : le socle P1 (``integrations.progres``) n'expose
que la **lecture** des etudiants (``students.list`` / ``students.get`` /
``health``). Aucun contrat officiel de push d'absence n'existe dans le depot.
L'operation ``POST attendance/push`` utilisee ici est donc simulee cote P3 et
doit etre remplacee le jour ou PROGRES publie ce contrat.

Le transport, la journalisation (``integrations.IntegrationLog``), les
tentatives et les erreurs sont ceux du socle P1 ; seuls l'idempotence
(``ProgresSync``) et le backoff sont propres a P3.
"""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from core.exceptions import IntegrationError
from integrations.base import BaseIntegrationClient, HttpTransport
from integrations.models import IntegrationProvider

from ..constants import PROGRES_SYNC_STATUS_CHOICES, AttendanceStatus, ProgresSyncStatus
from ..models import AttendanceSession, ProgresSync

DEFAULT_MAX_ATTEMPTS = 5


def progres_settings() -> dict:
    return dict(getattr(settings, "PROGRES", {}) or {})


def configured() -> bool:
    """Vrai si une URL PROGRES est configuree (sinon rien n'est envoye)."""
    return bool(progres_settings().get("BASE_URL"))


def max_attempts() -> int:
    value = getattr(settings, "ATTENDANCE_PROGRES_MAX_ATTEMPTS", DEFAULT_MAX_ATTEMPTS)
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return DEFAULT_MAX_ATTEMPTS


class AttendanceProgresClient(BaseIntegrationClient):
    """Client de push des absences (operation simulee, cf. docstring du module)."""

    provider = IntegrationProvider.PROGRES
    operation = "attendance.push"

    def push_absence(self, payload: dict, idempotency_key: str) -> str:
        """Envoie une absence ; retourne l'identifiant externe fourni."""
        data = self.call(
            self.operation,
            {**payload, "idempotency_key": idempotency_key},
            method="POST",
            external_id=payload.get("external_attendance_id", ""),
        )
        return str(data.get("id") or data.get("reference") or "")


def _payload(sync: ProgresSync) -> dict:
    record = sync.record
    session = record.attendance_session
    return {
        "external_attendance_id": sync.idempotency_key,
        "student_matricule": record.matricule,
        "module_id": session.module_id,
        "module": session.module.full_code,
        "program": session.program.code,
        "level": session.level,
        "academic_year": session.academic_year.label,
        "timetable_session_id": session.timetable_session_id,
        "session_date": session.session_date.isoformat(),
        "status": record.status,
        "absence_state": record.absence_state,
        "method": record.method,
        "marked_at": record.marked_at.isoformat(),
    }


def enqueue_session(session: AttendanceSession) -> int:
    """Met en file les absences (uniquement) d'une seance cloturee."""
    created = 0
    records = session.records.filter(status=AttendanceStatus.ABSENT).select_related(
        "attendance_session", "attendance_session__module"
    )
    for record in records:
        key = f"attendance-{record.pk}-{record.status}"
        _, was_created = ProgresSync.objects.get_or_create(
            record=record,
            defaults={"idempotency_key": key, "status": ProgresSyncStatus.PENDING},
        )
        if was_created:
            created += 1
    return created


def sync_pending(limit: int = 50) -> dict:
    now = timezone.now()
    # Un echec ayant epuise ses tentatives n'est plus jamais relance
    # automatiquement (auparavant il etait renvoye a chaque synchronisation).
    pending = (
        ProgresSync.objects.select_related(
            "record",
            "record__attendance_session__module__teaching_unit__program",
            "record__attendance_session__program",
            "record__attendance_session__academic_year",
        )
        .filter(
            Q(status=ProgresSyncStatus.PENDING)
            | Q(status=ProgresSyncStatus.FAILED, attempts__lt=max_attempts())
        )
        .filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
        .order_by("pk")[:limit]
    )

    sent = failed = skipped = 0
    is_configured = configured()
    client = AttendanceProgresClient(transport=HttpTransport()) if is_configured else None

    for sync in pending:
        if client is None:
            sync.status = ProgresSyncStatus.SKIPPED
            sync.last_error = "PROGRES non configure (settings.PROGRES['BASE_URL'] vide)."
            sync.next_attempt_at = None
            sync.save(update_fields=["status", "last_error", "next_attempt_at", "updated_at"])
            skipped += 1
            continue

        sync.attempts += 1
        try:
            external_id = client.push_absence(_payload(sync), sync.idempotency_key)
        except IntegrationError as exc:
            sync.status = ProgresSyncStatus.FAILED
            sync.last_error = str(exc)[:500]
            sync.sent_at = None
            if sync.attempts >= max_attempts():
                sync.next_attempt_at = None
            else:
                delay = min(2**sync.attempts, 300)
                sync.next_attempt_at = now + timedelta(seconds=delay)
            sync.save(
                update_fields=[
                    "status",
                    "attempts",
                    "last_error",
                    "sent_at",
                    "next_attempt_at",
                    "updated_at",
                ]
            )
            failed += 1
            continue

        sync.status = ProgresSyncStatus.SENT
        sync.external_id = external_id[:100]
        sync.last_error = ""
        sync.sent_at = now
        sync.next_attempt_at = None
        sync.save(
            update_fields=[
                "status",
                "attempts",
                "external_id",
                "last_error",
                "sent_at",
                "next_attempt_at",
                "updated_at",
            ]
        )
        sent += 1

    return {
        "sent": sent,
        "failed": failed,
        "skipped": skipped,
        "configured": is_configured,
    }


def status_summary(queryset=None) -> dict:
    """Compteurs par statut (une seule requete), sur la portee fournie."""
    base = ProgresSync.objects.all() if queryset is None else queryset
    counts: dict[str, int] = {status: 0 for status, _label in PROGRES_SYNC_STATUS_CHOICES}
    for row in base.order_by().values("status").annotate(total=Count("pk")):
        counts[row["status"]] = row["total"]
    return {"configured": configured(), "counts": counts}
