from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('cyber', '0011_knowledge_workspace')]
    operations = [
        migrations.AddField('cyberdocument', 'slicing', models.JSONField(default=dict, blank=True)),
        migrations.AddField('cyberdocument', 'reviewed_digest', models.CharField(max_length=64, blank=True, default='')),
        migrations.CreateModel(
            name='CyberLibraryLink',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('kind', models.CharField(max_length=16)),
                ('document', models.ForeignKey(on_delete=models.CASCADE, related_name='links', to='cyber.cyberdocument')),
                ('folder', models.ForeignKey(blank=True, null=True, on_delete=models.PROTECT, to='cyber.cyberfolder')),
            ],
            options={'constraints': [models.UniqueConstraint(fields=['document', 'kind'], name='cyber_extra_library')]},
        ),
        migrations.CreateModel(
            name='CyberSource',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('revision', models.PositiveIntegerField()),
                ('document', models.ForeignKey(on_delete=models.CASCADE, related_name='sources', to='cyber.cyberdocument')),
                ('pages', models.JSONField()),
            ],
            options={'constraints': [models.UniqueConstraint(fields=['document', 'revision'], name='cyber_source_revision')]},
        ),
        migrations.AddField('cyberdocument', 'valid_from', models.DateField(blank=True, null=True)),
        migrations.AddField('cyberdocument', 'valid_until', models.DateField(blank=True, null=True)),
        migrations.CreateModel(
            name='CyberOriginal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('revision', models.PositiveIntegerField()),
                ('private_path', models.CharField(max_length=1000)),
                ('edition', models.CharField(blank=True, max_length=60)),
                ('source_date', models.DateField(null=True)),
                ('archived_at', models.DateTimeField(auto_now_add=True)),
                ('document', models.ForeignKey(on_delete=models.CASCADE, related_name='originals', to='cyber.cyberdocument')),
            ],
            options={'constraints': [models.UniqueConstraint(fields=['document', 'revision'], name='cyber_original_revision')]},
        ),
    ]
