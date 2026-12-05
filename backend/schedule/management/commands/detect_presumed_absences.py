"""CDC M3 / RG-14 : detecte les absences enseignants presumees.

A planifier (tache cron ou planificateur Windows) toutes les 5 minutes :
une seance publiee dont la feuille de presence n'est pas ouverte 15 minutes
apres son debut genere une absence presumee et notifie N1.
"""
from __future__ import annotations

from django.core.management.base import BaseCommand

from schedule.teacher_absences.services import detect_presumed_absences


class Command(BaseCommand):
    help = "Detecte les absences enseignants presumees (presence non ouverte a +15 min)."

    def handle(self, *args, **options):
        created = detect_presumed_absences()
        self.stdout.write(self.style.SUCCESS(f"{len(created)} absence(s) presumee(s) detectee(s)."))
        for absence in created:
            self.stdout.write(f"  #{absence.pk} seance {absence.session_id} - {absence.teacher}")