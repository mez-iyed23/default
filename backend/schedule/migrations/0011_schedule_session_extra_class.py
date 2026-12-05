from django.db import migrations, models


class Migration(migrations.Migration):
    # ``0003_alter_schedulesession_session_type`` est une seconde feuille
    # (branche issue de 0002) : la nommer ici referme le graphe sans modifier
    # les migrations existantes.
    dependencies = [
        ("schedule", "0010_debtsessionchoice_per_conflict_slot"),
        ("schedule", "0003_alter_schedulesession_session_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="schedulesession",
            name="is_extra",
            field=models.BooleanField(db_index=True, default=False, verbose_name="cours supplementaire"),
        ),
        migrations.AddField(
            model_name="schedulesession",
            name="extra_reason",
            field=models.CharField(
                blank=True,
                default="",
                max_length=255,
                verbose_name="motif du cours supplementaire",
            ),
        ),
    ]
