import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("residency", "0006_appeal_center")]
    operations = [
        migrations.CreateModel(name="Invitation", fields=[
            ("token", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("membership", models.ForeignKey(to="residency.membership", on_delete=models.CASCADE)),
            ("expires_at", models.DateTimeField(null=True)),
            ("revoked", models.BooleanField(default=False)),
            ("application", models.OneToOneField(to="residency.residentapplication", null=True,
                                                  on_delete=models.CASCADE)),
        ])
    ]
