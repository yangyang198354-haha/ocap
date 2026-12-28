from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("resolutions", "0003_identity_labels_full")]
    operations = [
        migrations.AddField("resolution", "reissue_reason", models.TextField(blank=True, default="")),
    ]
