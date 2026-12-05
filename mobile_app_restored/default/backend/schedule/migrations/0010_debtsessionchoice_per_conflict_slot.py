import datetime

import django.db.models.deletion
from django.db import migrations, models


def _backfill_conflict_slot(apps, schema_editor):
    """Avant cette migration, une seule ligne existait par inscription en
    dette (``OneToOneField``) : son creneau de conflit n'etait pas stocke. On
    le derive au mieux a partir de la seance choisie elle-meme
    (``chosen_session``) : son propre jour de semaine / horaires sont une
    approximation raisonnable du creneau de conflit reel (identique quand la
    seance choisie est celle du module en dette ; tres proche sinon, un
    chevauchement partiel etant rarement eloigne de quelques minutes).
    Sans ce backfill, toute ligne preexistante resterait a la valeur par
    defaut (jour 0, 00:00-00:00), ne correspondrait plus a aucun conflit reel
    et l'etudiant verrait son choix « oublie » silencieusement."""
    DebtSessionChoice = apps.get_model('schedule', 'DebtSessionChoice')
    for choice in DebtSessionChoice.objects.select_related('chosen_session').all():
        session = choice.chosen_session
        choice.conflict_weekday = session.date.weekday()
        choice.conflict_start_time = session.start_time
        choice.conflict_end_time = session.end_time
        choice.save(update_fields=['conflict_weekday', 'conflict_start_time', 'conflict_end_time'])


class Migration(migrations.Migration):

    dependencies = [
        ('schedule', '0009_debtsessionchoice'),
    ]

    operations = [
        migrations.AlterField(
            model_name='debtsessionchoice',
            name='debt_enrollment',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='session_choices',
                to='academic_structure.debtenrollment',
                verbose_name='inscription en dette',
            ),
        ),
        migrations.AddField(
            model_name='debtsessionchoice',
            name='conflict_weekday',
            field=models.PositiveSmallIntegerField(default=0, verbose_name='jour de semaine du conflit'),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='debtsessionchoice',
            name='conflict_start_time',
            field=models.TimeField(default=datetime.time(0, 0), verbose_name='heure de debut du conflit'),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='debtsessionchoice',
            name='conflict_end_time',
            field=models.TimeField(default=datetime.time(0, 0), verbose_name='heure de fin du conflit'),
            preserve_default=False,
        ),
        migrations.RunPython(_backfill_conflict_slot, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='debtsessionchoice',
            constraint=models.UniqueConstraint(
                fields=('debt_enrollment', 'conflict_weekday', 'conflict_start_time', 'conflict_end_time'),
                name='unique_debt_choice_per_conflict_slot',
            ),
        ),
    ]
