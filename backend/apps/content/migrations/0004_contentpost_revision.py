from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("content", "0003_align_content_index_names_and_id")]

    operations = [
        migrations.AddField(
            model_name="contentpost",
            name="revision",
            field=models.JSONField(null=True, blank=True),
        ),
        migrations.AddField(
            model_name="draftpush",
            name="source_published_at",
            field=models.DateTimeField(null=True, blank=True),
        ),
    ]
