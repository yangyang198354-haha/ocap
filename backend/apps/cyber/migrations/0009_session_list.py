from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('cyber', '0008_kb_folders')]
    operations = [
        migrations.AddField('cybersession', 'title', models.CharField(blank=True, default='', max_length=50)),
        migrations.AddField('cybersession', 'hidden', models.BooleanField(default=False)),
    ]
