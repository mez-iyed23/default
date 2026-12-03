"""Crée les quatre catégories de ressources imposées par le cahier des charges."""

from django.db import migrations

CATEGORIES = (
    ("COURS", "Cours"),
    ("TD", "TD"),
    ("ANNALES", "Annales"),
    ("BIBLIOGRAPHIES", "Bibliographies"),
)


def creer_categories(apps, schema_editor):
    ResourceCategory = apps.get_model("organization", "ResourceCategory")
    for code, nom in CATEGORIES:
        ResourceCategory.objects.update_or_create(code=code, defaults={"nom": nom})


def supprimer_categories(apps, schema_editor):
    ResourceCategory = apps.get_model("organization", "ResourceCategory")
    ResourceCategory.objects.filter(code__in=[code for code, _ in CATEGORIES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(creer_categories, supprimer_categories),
    ]
