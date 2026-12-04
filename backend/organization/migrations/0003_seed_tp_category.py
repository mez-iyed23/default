"""Ajoute la catégorie « TP » (Travaux Pratiques) à la taxonomie pédagogique."""

from django.db import migrations

CODE = "TP"
LIBELLE = "TP"
DESCRIPTION = "Travaux Pratiques"


def ajouter_tp(apps, schema_editor):
    """Idempotent : la catégorie n'est créée que si elle est absente."""
    ResourceCategory = apps.get_model("organization", "ResourceCategory")
    ResourceCategory.objects.get_or_create(
        code=CODE,
        defaults={"nom": LIBELLE, "description": DESCRIPTION},
    )


def retirer_tp(apps, schema_editor):
    ResourceCategory = apps.get_model("organization", "ResourceCategory")
    ResourceCategory.objects.filter(code=CODE).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0002_seed_categories"),
    ]

    operations = [
        migrations.RunPython(ajouter_tp, retirer_tp),
    ]
