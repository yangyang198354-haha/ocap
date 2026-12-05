"""MOD-404: handwritten, reversible cyber-only initial schema."""
import uuid

from django.db import migrations, models
import django.db.models.deletion
import apps.cyber.models


def pk():
    return ("id", models.BigAutoField(primary_key=True, serialize=False, auto_created=True, verbose_name="ID"))


def fk(target, **kwargs):
    return models.ForeignKey(to=target, on_delete=django.db.models.deletion.CASCADE, **kwargs)


class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0005_authtoken_remember_kind")]
    operations = [
        migrations.CreateModel(name="CyberCapacity", fields=[("id", models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False, serialize=False))]),
        migrations.CreateModel(name="CyberDocument", fields=[pk(),
            ("title", models.CharField(max_length=200)), ("kind", models.CharField(max_length=16)),
            ("revision", models.PositiveIntegerField(default=1)), ("active", models.BooleanField(default=False)),
            ("state", models.CharField(max_length=24, default="QUEUED")), ("source_date", models.DateField(null=True, blank=True)),
            ("private_path", models.CharField(max_length=1000, blank=True)), ("error_code", models.CharField(max_length=64, null=True, blank=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)), ("updated_at", models.DateTimeField(auto_now=True))]),
        migrations.CreateModel(name="CyberChunk", fields=[pk(),
            ("document", fk("cyber.cyberdocument", related_name="chunks")), ("revision", models.PositiveIntegerField()),
            ("chunk_no", models.PositiveIntegerField()), ("text", models.TextField()), ("locator", models.CharField(max_length=100)),
            ("embedding", models.BinaryField()), ("dimension", models.PositiveIntegerField()), ("model_fingerprint", models.CharField(max_length=64))],
            options={"constraints": [models.UniqueConstraint(fields=["document", "revision", "chunk_no"], name="cyber_chunk_version_unique")]}),
        migrations.CreateModel(name="CyberJob", fields=[pk(), ("kind", models.CharField(max_length=16)),
            ("object_id", models.CharField(max_length=64)), ("revision", models.PositiveIntegerField(default=1)),
            ("state", models.CharField(max_length=16, default="QUEUED")), ("lease_until", models.DateTimeField(null=True, blank=True)),
            ("attempts", models.PositiveSmallIntegerField(default=0)), ("error_code", models.CharField(max_length=64, null=True, blank=True))],
            options={"indexes": [models.Index(fields=["state", "lease_until"], name="cyber_job_lease_idx")]}),
        migrations.CreateModel(name="CyberQuestion", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("user", fk("accounts.user")), ("question", models.TextField()), ("notice_version", models.CharField(max_length=32)),
            ("client_request_id", models.UUIDField()), ("state", models.CharField(max_length=16, default="QUEUED")),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("expires_at", models.DateTimeField(default=apps.cyber.models.retention_deadline, db_index=True))],
            options={"constraints": [models.UniqueConstraint(fields=["user", "client_request_id"], name="cyber_request_unique")]}),
        migrations.CreateModel(name="CyberEvent", fields=[pk(),
            ("question", fk("cyber.cyberquestion", related_name="events")), ("seq", models.PositiveIntegerField()),
            ("type", models.CharField(max_length=16)), ("payload", models.JSONField()), ("emitted_at", models.DateTimeField(null=True, blank=True))],
            options={"constraints": [models.UniqueConstraint(fields=["question", "seq"], name="cyber_event_seq_unique")]}),
        migrations.CreateModel(name="CyberRisk", fields=[pk(),
            ("question", models.OneToOneField(to="cyber.cyberquestion", on_delete=django.db.models.deletion.CASCADE, related_name="risk")),
            ("state", models.CharField(max_length=16, default="FAILED")), ("type", models.CharField(max_length=100, blank=True)),
            ("evidence", models.CharField(max_length=500, blank=True)), ("reason", models.CharField(max_length=1000, blank=True)),
            ("review_result", models.CharField(max_length=16, blank=True)), ("review_note", models.CharField(max_length=1000, blank=True)),
            ("reviewer", models.ForeignKey(to="accounts.adminaccount", on_delete=django.db.models.deletion.SET_NULL, null=True, blank=True)),
            ("reviewed_at", models.DateTimeField(null=True, blank=True))]),
    ]
