"""Reprise des donnees de l'ancien module ``timetable`` (``/api/v1/edt/``) dans M1.

L'ancien module P2 ``timetable`` faisait doublon avec ``schedule`` (M1) : il a
ete retire du code, mais ses tables (``timetable_*``) ne sont **jamais
supprimees** par ce retrait. Cette commande relit ces tables (SQL brut, l'app
n'etant plus installee) et recree les donnees equivalentes dans M1 :

* ``timetable_salle``  -> ``schedule.Room`` (meme code ; une salle deja
  presente dans M1 n'est jamais modifiee ; statut MAINTENANCE -> maintenance
  ouverte a partir de la date d'import) ;
* ``timetable_seance`` -> ``schedule.ScheduleSession`` : une seance
  ponctuelle donne une seance datee, une seance hebdomadaire donne une seance
  par semaine sur la periode commune du semestre de l'ancien module et du
  semestre P1 du module. BROUILLON -> brouillon, PUBLIEE et RATTRAPAGE ->
  publiee. Le groupe (``ModuleGroup``) devient le libelle de sous-groupe.

Garanties :

* simulation par defaut ; ``--apply`` ecrit tout ou rien (une transaction) ;
* idempotente : chaque seance importee porte la marque ``[EDT #id]`` dans ses
  remarques et n'est jamais importee deux fois ;
* les memes regles que l'API M1 sont appliquees (module actif, date dans le
  semestre, salle active et hors maintenance, aucun conflit enseignant /
  salle / groupe) ; une occurrence refusee est listee, jamais forcee ;
* les demandes de modification, notifications et journaux de l'ancien module
  sont seulement comptes : ils restent consultables dans leurs tables.
"""
from __future__ import annotations

import re
from datetime import date, time, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic_structure.models import Module

from ...constants import RoomKind, SessionStatus
from ...models import Room, ScheduleSession
from ...sessions.services import conflicts_for, module_context, validate_period

LEGACY_TABLES = ("timetable_salle", "timetable_creneau", "timetable_semestre", "timetable_seance")
COUNTED_TABLES = ("timetable_demandemodification", "timetable_notification", "timetable_journalaction")
STATUS_MAP = {
    "BROUILLON": SessionStatus.DRAFT,
    "PUBLIEE": SessionStatus.PUBLISHED,
    "RATTRAPAGE": SessionStatus.PUBLISHED,
}


def marker(seance_id: int) -> str:
    return f"[EDT #{seance_id}]"


def group_label_of(name: str | None) -> str:
    """``Groupe 1`` -> ``Groupe1`` (format des sous-groupes M1)."""
    return re.sub(r"[^A-Za-z0-9_-]", "", name or "")[:16]


def room_kind_of(code: str) -> str:
    upper = code.upper()
    if upper.startswith("AMPHI"):
        return RoomKind.AMPHI
    if upper.startswith(("LABO", "TP")):
        return RoomKind.LABO
    return RoomKind.SALLE


class _Rollback(Exception):
    """Annule la transaction en mode simulation."""


class Command(BaseCommand):
    help = "Importe dans M1 (schedule) les donnees de l'ancien module timetable (simulation par defaut)."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Ecrit reellement les donnees (sinon simulation).")

    # ------------------------------------------------------------------ lecture
    def _rows(self, sql: str, params=()) -> list[dict]:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def _count(self, table: str) -> int:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) FROM {connection.ops.quote_name(table)}")
            return cursor.fetchone()[0]

    @staticmethod
    def _as_date(value):
        return date.fromisoformat(value) if isinstance(value, str) else value

    @staticmethod
    def _as_time(value):
        return time.fromisoformat(value) if isinstance(value, str) else value

    # ------------------------------------------------------------------ commande
    def handle(self, *args, **options):
        tables = set(connection.introspection.table_names())
        missing = [name for name in LEGACY_TABLES if name not in tables]
        if missing:
            self.stdout.write(f"Aucune donnee a reprendre : tables absentes ({', '.join(missing)}).")
            return

        report = {"rooms": 0, "rooms_existing": 0, "sessions": 0, "skipped_existing": 0, "rejected": []}
        try:
            with transaction.atomic():
                self._import(report)
                if not options["apply"]:
                    raise _Rollback
        except _Rollback:
            pass
        except Exception as error:  # pragma: no cover - remonte proprement
            raise CommandError(f"Import annule, aucune donnee ecrite : {error}") from error

        mode = "IMPORT EFFECTUE" if options["apply"] else "SIMULATION (rien n'est ecrit ; relancer avec --apply)"
        self.stdout.write(mode)
        self.stdout.write(f"  Salles creees : {report['rooms']} (deja presentes : {report['rooms_existing']})")
        self.stdout.write(f"  Seances creees : {report['sessions']} (deja importees : {report['skipped_existing']})")
        self.stdout.write(f"  Occurrences refusees : {len(report['rejected'])}")
        for line in report["rejected"][:100]:
            self.stdout.write(f"    - {line}")
        for table in COUNTED_TABLES:
            if table in tables:
                self.stdout.write(f"  {table} : {self._count(table)} ligne(s) conservee(s), non reprise(s)")

    def _import(self, report: dict) -> None:
        today = timezone.localdate()
        rooms: dict[int, Room] = {}
        for row in self._rows("SELECT id, code, batiment, capacite, statut FROM timetable_salle ORDER BY id"):
            room = Room.objects.filter(code=row["code"]).first()
            if room is None:
                maintenance = row["statut"] == "MAINTENANCE"
                room = Room.objects.create(
                    code=row["code"],
                    name=row["code"],
                    building=row["batiment"] or "",
                    capacity=max(int(row["capacite"] or 1), 1),
                    kind=room_kind_of(row["code"]),
                    maintenance_start=today if maintenance else None,
                    maintenance_reason="Statut MAINTENANCE de l'ancien module" if maintenance else "",
                )
                report["rooms"] += 1
            else:
                report["rooms_existing"] += 1
            rooms[row["id"]] = room

        slots = {
            row["id"]: (self._as_time(row["heure_debut"]), self._as_time(row["heure_fin"]))
            for row in self._rows("SELECT id, heure_debut, heure_fin FROM timetable_creneau")
        }
        semesters = {
            row["id"]: (self._as_date(row["date_debut"]), self._as_date(row["date_fin"]))
            for row in self._rows("SELECT id, date_debut, date_fin FROM timetable_semestre")
        }
        groups = {
            row["id"]: row["nom"] for row in self._rows("SELECT id, nom FROM access_control_modulegroup")
        }
        users = get_user_model().objects.in_bulk()
        modules = Module.objects.select_related("teaching_unit__semester__academic_year", "teaching_unit__program").in_bulk()
        imported = set(
            ScheduleSession.objects.filter(notes__startswith="[EDT #").values_list("notes", flat=True)
        )

        seances = self._rows(
            "SELECT id, semestre_id, module_id, type, groupe_id, enseignant_id, salle_id, jour, creneau_id, "
            "date_ponctuelle, statut, created_by_id FROM timetable_seance ORDER BY id"
        )
        now = timezone.now()
        for row in seances:
            tag = marker(row["id"])
            if any(note.startswith(tag) for note in imported):
                report["skipped_existing"] += 1
                continue
            label = f"seance EDT #{row['id']}"
            module = modules.get(row["module_id"])
            teacher = users.get(row["enseignant_id"])
            if module is None or teacher is None or row["creneau_id"] not in slots:
                report["rejected"].append(f"{label} : module, enseignant ou creneau introuvable.")
                continue
            try:
                context = module_context(module)
            except ValidationError as error:
                report["rejected"].append(f"{label} : {error.detail}")
                continue
            start, end = slots[row["creneau_id"]]
            room = rooms[row["salle_id"]]
            status = STATUS_MAP.get(row["statut"], SessionStatus.DRAFT)
            group_label = group_label_of(groups.get(row["groupe_id"])) if row["groupe_id"] else ""

            if row["date_ponctuelle"]:
                days = [self._as_date(row["date_ponctuelle"])]
            else:
                first, last = semesters[row["semestre_id"]]
                p1_first = context["semester"].start_date or context["academic_year"].start_date
                p1_last = context["semester"].end_date or context["academic_year"].end_date
                first, last = max(first, p1_first), min(last, p1_last)
                day = first + timedelta(days=(int(row["jour"]) - first.weekday()) % 7)
                days = []
                while day <= last:
                    days.append(day)
                    day += timedelta(weeks=1)

            for day in days:
                where = f"{label} le {day:%d/%m/%Y}"
                if room.under_maintenance(day) or not room.is_active:
                    report["rejected"].append(f"{where} : salle {room.code} indisponible.")
                    continue
                data = {
                    **context,
                    "module": module,
                    "teacher": teacher,
                    "room": room,
                    "session_type": row["type"],
                    "group_label": group_label,
                    "date": day,
                    "start_time": start,
                    "end_time": end,
                }
                try:
                    validate_period(day, start, end, context["semester"])
                except ValidationError as error:
                    report["rejected"].append(f"{where} : {error.detail}")
                    continue
                conflicts = conflicts_for(data)
                if conflicts:
                    report["rejected"].append(f"{where} : conflit avec la seance M1 #{conflicts[0]['session_id']}.")
                    continue
                ScheduleSession.objects.create(
                    **data,
                    status=status,
                    published_at=now if status == SessionStatus.PUBLISHED else None,
                    notes=f"{tag} Reprise de l'ancien module"
                    + (" (rattrapage)" if row["statut"] == "RATTRAPAGE" else ""),
                    created_by=users.get(row["created_by_id"]),
                )
                report["sessions"] += 1
