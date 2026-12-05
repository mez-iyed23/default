"""Reprise des donnees de l'ancien module ``timetable`` (``import_legacy_timetable``).

Les tables ``timetable_*`` sont recreees a la main (l'application n'est plus
installee), comme elles subsistent dans une base migree avant son retrait.
"""
from __future__ import annotations

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.db import connection

from access_control.models import ModuleGroup
from schedule.models import Room, ScheduleSession

from .base import ScheduleTestCase

LEGACY_DDL = (
    "CREATE TABLE timetable_salle (id integer PRIMARY KEY, code varchar(20), batiment varchar(100), "
    "capacite integer, statut varchar(20))",
    "CREATE TABLE timetable_creneau (id integer PRIMARY KEY, heure_debut time, heure_fin time)",
    "CREATE TABLE timetable_semestre (id integer PRIMARY KEY, date_debut date, date_fin date)",
    "CREATE TABLE timetable_seance (id integer PRIMARY KEY, semestre_id integer, module_id integer, "
    "type varchar(5), groupe_id integer NULL, enseignant_id integer, salle_id integer, jour integer, "
    "creneau_id integer, date_ponctuelle date NULL, statut varchar(20), created_by_id integer NULL)",
    "CREATE TABLE timetable_demandemodification (id integer PRIMARY KEY, statut varchar(20))",
)


class LegacyTimetableImportTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        with connection.cursor() as cursor:
            for ddl in LEGACY_DDL:
                cursor.execute(ddl)
        self.addCleanup(self._drop)
        self.group = ModuleGroup.objects.create(module=self.module, nom="Groupe 1")
        # Semestre de l'ancien module : 3 semaines a partir du lundi de test.
        self.first = self.monday
        self.last = self.monday + timedelta(weeks=2, days=4)
        self.insert("timetable_semestre", 1, self.first, self.last)
        self.insert("timetable_creneau", 1, "08:30:00", "10:00:00")
        self.insert("timetable_salle", 1, "A101", "Bat A", 40, "DISPONIBLE")  # existe deja dans M1
        self.insert("timetable_salle", 2, "LEG-MNT", "Bat D", 25, "MAINTENANCE")
        self.insert("timetable_salle", 3, "LEG-1", "Bat B", 30, "DISPONIBLE")
        self.insert("timetable_demandemodification", 1, "EN_ATTENTE")

    def _drop(self):
        with connection.cursor() as cursor:
            for table in ("timetable_seance", "timetable_semestre", "timetable_creneau", "timetable_salle",
                          "timetable_demandemodification"):
                cursor.execute(f"DROP TABLE IF EXISTS {table}")

    def insert(self, table, *values):
        marks = ", ".join(["%s"] * len(values))
        with connection.cursor() as cursor:
            cursor.execute(f"INSERT INTO {table} VALUES ({marks})", values)

    def seance(self, pk, *, salle=3, jour=0, date=None, groupe=None, statut="PUBLIEE"):
        self.insert("timetable_seance", pk, 1, self.module.pk, "TD", groupe, self.teacher.pk, salle, jour, 1,
                    date, statut, self.n1.pk)

    def run_import(self, *args) -> str:
        out = StringIO()
        call_command("import_legacy_timetable", *args, stdout=out)
        return out.getvalue()

    def test_dry_run_writes_nothing(self):
        self.seance(1)
        output = self.run_import()
        self.assertIn("SIMULATION", output)
        self.assertIn("Seances creees : 3", output)
        self.assertFalse(ScheduleSession.objects.exists())
        self.assertFalse(Room.objects.filter(code="LEG-1").exists())

    def test_weekly_session_becomes_one_dated_session_per_week(self):
        self.seance(1, groupe=self.group.pk)
        self.run_import("--apply")
        sessions = ScheduleSession.objects.order_by("date")
        self.assertEqual([s.date for s in sessions], [self.first + timedelta(weeks=n) for n in range(3)])
        first = sessions[0]
        self.assertEqual((first.status, first.group_label, first.room.code), ("PUBLISHED", "Groupe1", "LEG-1"))
        self.assertEqual((str(first.start_time), str(first.end_time)), ("08:30:00", "10:00:00"))
        self.assertEqual((first.program, first.level), (self.program, 1))  # deduits du module P1
        self.assertTrue(first.notes.startswith("[EDT #1]"))
        self.assertIsNotNone(first.published_at)

    def test_import_is_idempotent(self):
        self.seance(1)
        self.run_import("--apply")
        output = self.run_import("--apply")
        self.assertIn("deja importees : 1", output)
        self.assertEqual(ScheduleSession.objects.count(), 3)

    def test_rooms_are_created_once_and_existing_rooms_kept(self):
        self.run_import("--apply")
        self.assertEqual(Room.objects.get(code="A101").name, "Salle A101")  # inchangee
        legacy = Room.objects.get(code="LEG-MNT")
        self.assertIsNotNone(legacy.maintenance_start)  # statut MAINTENANCE repris
        self.assertEqual(Room.objects.get(code="LEG-1").capacity, 30)

    def test_occurrences_in_conflict_or_in_maintenance_are_rejected_not_forced(self):
        self.create_id(date=self.first.isoformat(), start_time="09:00", end_time="10:30")  # meme enseignant
        self.seance(1, salle=1)
        self.seance(2, salle=2, date=self.first + timedelta(days=2), statut="BROUILLON")
        output = self.run_import("--apply")
        self.assertIn("Occurrences refusees : 2", output)
        self.assertIn("conflit", output)
        self.assertIn("LEG-MNT indisponible", output)
        imported = ScheduleSession.objects.filter(notes__startswith="[EDT #")
        self.assertEqual(imported.count(), 2)  # semaines 2 et 3 de la seance 1
        self.assertIn("timetable_demandemodification : 1 ligne(s) conservee(s)", output)

    def test_without_legacy_tables_the_command_does_nothing(self):
        self._drop()
        self.assertIn("Aucune donnee a reprendre", self.run_import("--apply"))
