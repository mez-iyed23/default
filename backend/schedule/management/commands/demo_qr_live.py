"""Rafraichit (ou cree) une seance demo dont le compteur QR no-show vient de
commencer, pour que le decompte de ``QrNoShowCounter`` soit visible tout de
suite, quel que soit le moment ou cette commande est lancee.

``seed_demo`` choisit une seance dont la fenetre RG-09/QR est ouverte *au
moment du seed* : des minutes ou des heures plus tard (nouvel appareil,
nouvelle session de demo), cette fenetre est depassee et le compteur
n'affiche plus un decompte en direct mais l'etat "absence presumee".

Cette commande cree une nouvelle seance (meme module/programme/salle/groupe
qu'une seance existante de l'enseignant), datee d'aujourd'hui et dont le
debut est "maintenant moins une minute" : le compteur repart aussitot, sans
toucher aux seances et presences deja enregistrees.
"""
from __future__ import annotations

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from authentication.models import User
from schedule.models import ScheduleSession
from schedule.constants import SessionStatus


class Command(BaseCommand):
    help = "Cree une seance demo dont le compteur QR (no-show) vient de demarrer."

    def _nettoyer_anciennes_seances(self, teacher) -> None:
        """Supprime les seances demo precedentes de cet enseignant.

        Lancee a chaque demarrage du conteneur (voir ``render.yaml``), cette
        commande doit rester idempotente : sans ce nettoyage, chaque reveil
        apres mise en veille (plan gratuit) empilerait une nouvelle seance
        "DEMO:QR_TIMER_LIVE" en plus des precedentes (deja declarees absentes),
        et le compteur afficherait plusieurs lignes perimees au lieu d'une
        seule, fraiche.
        """
        from attendance.models import AttendanceRecord, AttendanceSession

        anciennes = ScheduleSession.objects.filter(teacher=teacher, notes="DEMO:QR_TIMER_LIVE")
        ids = list(anciennes.values_list("pk", flat=True))
        if not ids:
            return
        AttendanceRecord.objects.filter(attendance_session__timetable_session_id__in=ids).delete()
        AttendanceSession.objects.filter(timetable_session_id__in=ids).delete()
        anciennes.delete()  # cascade : TeacherAbsence lie a ces seances.

    def add_arguments(self, parser):
        parser.add_argument(
            "--teacher",
            default="ENS-0042",
            help="Matricule de l'enseignant demo (defaut : ENS-0042).",
        )
        parser.add_argument(
            "--duration",
            type=int,
            default=90,
            help="Duree de la seance en minutes (defaut : 90).",
        )

    def handle(self, *args, **options):
        matricule = options["teacher"]
        try:
            teacher = User.objects.get(matricule=matricule)
        except User.DoesNotExist as exc:
            raise CommandError(
                f"Enseignant '{matricule}' introuvable : lancez d'abord "
                "'python manage.py seed_demo'."
            ) from exc

        self._nettoyer_anciennes_seances(teacher)

        template = (
            ScheduleSession.objects.filter(teacher=teacher)
            .select_related("module", "program", "semester", "academic_year", "room")
            .order_by("-pk")
            .first()
        )
        if template is None:
            raise CommandError(
                f"Aucune seance existante pour '{matricule}' a copier : lancez "
                "d'abord 'python manage.py seed_demo'."
            )

        now = timezone.localtime()
        start = now - timedelta(minutes=1)
        end = start + timedelta(minutes=options["duration"])
        session = ScheduleSession.objects.create(
            module=template.module,
            program=template.program,
            semester=template.semester,
            academic_year=template.academic_year,
            level=template.level,
            group_label=template.group_label,
            teacher=teacher,
            room=template.room,
            session_type=template.session_type,
            date=now.date(),
            start_time=start.time(),
            end_time=end.time(),
            status=SessionStatus.PUBLISHED,
            notes="DEMO:QR_TIMER_LIVE",
            published_at=now,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Seance #{session.pk} creee pour {teacher.nom_complet or matricule} : "
                f"{session.start_time}-{session.end_time}. Le compteur QR demarre maintenant."
            )
        )
