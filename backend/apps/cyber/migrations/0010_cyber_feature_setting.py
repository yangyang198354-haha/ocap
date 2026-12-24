from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('cyber', '0009_session_list')]
    operations = [
        migrations.CreateModel(
            name='CyberFeatureSetting',
            fields=[
                ('id', models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ('enabled', models.BooleanField(default=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
