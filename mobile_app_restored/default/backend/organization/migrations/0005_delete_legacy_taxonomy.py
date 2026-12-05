"""Supprime la taxonomie dupliquee : les modules viennent d'academic_structure."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("organization", "0004_alter_resourcecategory_code"),
        ("access_control", "0003_alter_enrollment_created_at_and_more"),
        ("forum", "0002_alter_forumthread_module"),
        # L'ancien module ``timetable`` (retire) dependait d'organization.Module ;
        # il a ete livre dans le meme commit que cette migration, qui ne peut donc
        # plus etre appliquee avant lui. Dependance retiree avec l'application.
        ("uploads", "0004_alter_resource_created_at_alter_resource_module_and_more"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="resourcecategory",
            options={
                "ordering": ("code",),
                "verbose_name": "categorie de ressource",
                "verbose_name_plural": "categories de ressources",
            },
        ),
        migrations.AlterField(
            model_name="resourcecategory",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, verbose_name="creee le"),
        ),
        migrations.AlterField(
            model_name="resourcecategory",
            name="updated_at",
            field=models.DateTimeField(auto_now=True, verbose_name="modifiee le"),
        ),
        migrations.DeleteModel(name="Module"),
        migrations.DeleteModel(name="Niveau"),
        migrations.DeleteModel(name="Specialite"),
    ]
