"""Commande de vérification du délai de kachf el-ghiyab (15 min + 5 min).

À lancer par un planificateur (cron / tâche planifiée) pendant les heures de
cours : crée les notifications urgentes des séances dont l'appel n'a pas été
ouvert (ou soumis) 15 minutes après le début, puis signale le dépassement.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from mobile_api.services import pending_rollcalls, teaching_sessions


class Command(BaseCommand):
    help = (
        "Crée les alertes « لم تقم بكشف الغياب » (15 min) et le dépassement "
        "(5 min supplémentaires) pour les séances enseignées du jour."
    )

    def handle(self, *args, **options):
        teachers = (
            get_user_model()
            .objects.filter(is_active=True)
            .filter(schedule_sessions__isnull=False)
            .distinct()
        )
        total = 0
        for teacher in teachers:
            if not teaching_sessions(teacher).exists():
                continue
            total += len(pending_rollcalls(teacher))
        self.stdout.write(
            self.style.SUCCESS(
                f"{total} alerte(s) de kachf el-ghiyab traitée(s)."
            )
        )
