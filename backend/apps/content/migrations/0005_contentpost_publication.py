from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("content", "0004_contentpost_revision")]

    operations = [
        migrations.AddField(
            model_name="contentpost",
            name="publication",
            field=models.JSONField(default=dict, blank=True),
        ),
    ]
