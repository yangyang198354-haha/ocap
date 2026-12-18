"""MOD-465: scoped hand-written migration for knowledge-base folders."""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cyber", "0007_audit_checkpoint"),
    ]

    operations = [
        migrations.CreateModel(
            name="CyberFolder",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=200)),
                ("version", models.PositiveIntegerField(default=1)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="children", to="cyber.cyberfolder")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("parent", "name"), name="cyber_folder_sibling_unique"),
                ],
            },
        ),
        migrations.AddField(
            model_name="cyberdocument",
            name="folder",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="documents", to="cyber.cyberfolder"),
        ),
        migrations.AddField(
            model_name="cyberdocument",
            name="version",
            field=models.PositiveIntegerField(default=1),
        ),
    ]
