"""Initialise le référentiel des rôles.

Une migration de données (et non une fixture) garantit que tout environnement
migré — y compris la base de test — possède les six rôles dès le départ. Les
codes sont stables : ce sont eux que référencent les permissions et l'audit.
"""

from __future__ import annotations

from django.db import migrations

ROLES = (
    ("A1", "A1 — Étudiant", 10, "Consultation de son parcours et de ses données."),
    ("A2", "A2 — Enseignant", 20, "Gestion de ses modules : séances, assiduité, ressources."),
    ("A3", "A3 — Appui technique (ATS)", 30, "Support technique et opérationnel."),
    ("N1", "N1 — Département", 40, "Pilotage d'un département."),
    ("N2", "N2 — Faculté", 50, "Pilotage d'une faculté."),
    ("N3", "N3 — Rectorat", 60, "Autorité supérieure : rôles, permissions, comptes."),
)


def seed_roles(apps, schema_editor):
    Role = apps.get_model("authorization", "Role")
    for code, label, level, description in ROLES:
        Role.objects.get_or_create(
            code=code,
            defaults={
                "label": label,
                "authority_level": level,
                "description": description,
                "is_assignable": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("authorization", "0001_initial"),
    ]

    operations = [
        # ``noop`` en retour : on ne supprime jamais un référentiel de rôles,
        # car des attributions peuvent y être rattachées.
        migrations.RunPython(seed_roles, migrations.RunPython.noop),
    ]
