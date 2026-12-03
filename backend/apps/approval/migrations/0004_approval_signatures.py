"""MOD-SIG-01：单份模板、审批签字和首次签字的单据快照；不回填历史。"""
import uuid

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("approval", "0003_approval_steps")]

    operations = [
        migrations.AddField(model_name="approvalinstance", name="document_snapshot",
                            field=models.JSONField(null=True, blank=True)),
        migrations.AddField(model_name="approvalaction", name="signature",
                            field=models.JSONField(null=True, blank=True)),
        migrations.AddField(model_name="approvalaction", name="signed_actor_label",
                            field=models.CharField(max_length=128, blank=True, default="")),
        migrations.CreateModel(name="ApprovalSignatureTemplate", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("drawing", models.JSONField()),
            ("version", models.UUIDField(default=uuid.uuid4, editable=False)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                related_name="approval_signature_template", to="accounts.user")),
        ]),
    ]
