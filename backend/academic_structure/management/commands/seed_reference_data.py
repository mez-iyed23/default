"""Commande ``seed_reference_data``.

Crée un jeu de données académiques minimal et **idempotent** pour pouvoir
démarrer le front et tester les modules des autres équipes :

    python manage.py seed_reference_data

Les données sont fictives : aucune donnée réelle d'étudiant n'est inventée.
"""

from __future__ import annotations

import datetime as dt

from django.core.management.base import BaseCommand
from django.db import transaction

from academic_structure.models import (
    AcademicYear,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    TeachingUnit,
)


class Command(BaseCommand):
    help = "Crée une structure académique de démonstration (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        faculty, _ = Faculty.objects.get_or_create(
            code="FST", defaults={"name": "Faculté des Sciences et Techniques"}
        )
        department, _ = Department.objects.get_or_create(
            faculty=faculty,
            code="INFO",
            defaults={"name": "Département Informatique"},
        )
        program, _ = Program.objects.get_or_create(
            department=department,
            code="GL",
            defaults={
                "name": "Génie Logiciel",
                "degree": Program.Degree.LICENCE,
                "duration_years": 3,
            },
        )
        year, _ = AcademicYear.objects.get_or_create(
            label="2025-2026",
            defaults={
                "start_date": dt.date(2025, 9, 15),
                "end_date": dt.date(2026, 7, 15),
                "is_current": True,
            },
        )

        for number in (1, 2):
            semester, _ = Semester.objects.get_or_create(
                program=program,
                academic_year=year,
                number=number,
                defaults={"label": f"Semestre {number}"},
            )
            unit, _ = TeachingUnit.objects.get_or_create(
                program=program,
                code=f"UE-S{number}-ALGO",
                defaults={
                    "semester": semester,
                    "name": f"Algorithmique et programmation S{number}",
                    "credits": 6,
                },
            )
            for code, name, credits in (
                ("ALGO", "Algorithmique", 3),
                ("PROG", "Programmation", 3),
            ):
                Module.objects.get_or_create(
                    teaching_unit=unit,
                    code=code,
                    defaults={"name": name, "credits": credits, "coefficient": 1},
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Structure de démonstration prête : "
                f"{faculty.code} / {department.code} / {program.code} / {year.label}"
            )
        )
        self.stdout.write(
            "Modules créés : " + ", ".join(
                module.full_code for module in Module.objects.filter(
                    teaching_unit__program=program
                ).select_related("teaching_unit__program")
            )
        )
