from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('cyber', '0006_trace_details')]
    operations = [migrations.CreateModel(
        name='CyberAuditCheckpoint',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('attempt', models.PositiveSmallIntegerField(default=1)),
            ('batches', models.JSONField(default=dict)),
            ('snapshot', models.JSONField(default=dict)),
            ('diagnostics', models.JSONField(default=list)),
            ('trace_count', models.PositiveIntegerField(default=0)),
            ('trace_digest', models.CharField(blank=True, default='', max_length=64)),
            ('ordinal', models.PositiveIntegerField(default=0)),
            ('state', models.CharField(default='RUNNING', max_length=16)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('question', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='audit_checkpoints', to='cyber.cyberquestion')),
        ],
        options={'constraints': [models.UniqueConstraint(fields=('question', 'attempt'), name='cyber_audit_attempt_unique')]},
    )]
