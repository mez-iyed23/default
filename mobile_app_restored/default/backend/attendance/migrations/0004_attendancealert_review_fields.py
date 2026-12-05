from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("attendance", "0003_exclusion_pending_unique"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="attendancealert",
            name="review_reason",
            field=models.TextField(blank=True, default="", verbose_name="motif de decision"),
        ),
        migrations.AddField(
            model_name="attendancealert",
            name="review_status",
            field=models.CharField(
                choices=[
                    ("PENDING", "En attente"),
                    ("APPROVED", "Approuvee"),
                    ("REJECTED", "Rejetee"),
                ],
                default="PENDING",
                max_length=12,
                verbose_name="statut de revue",
            ),
        ),
        migrations.AddField(
            model_name="attendancealert",
            name="reviewed_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="revu le"),
        ),
        migrations.AddField(
            model_name="attendancealert",
            name="reviewed_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="attendance_alerts_reviewed",
                to=settings.AUTH_USER_MODEL,
                verbose_name="revu par",
            ),
        ),
    ]
