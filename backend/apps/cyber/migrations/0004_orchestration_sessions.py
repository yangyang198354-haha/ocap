# MOD-442/445: handwritten session and bounded execution storage.
import uuid
import django.db.models.deletion
from django.db import migrations, models


def isolated_sessions(apps, schema_editor):
    Question = apps.get_model('cyber', 'CyberQuestion')
    Session = apps.get_model('cyber', 'CyberSession')
    for question in Question.objects.using(schema_editor.connection.alias).iterator(chunk_size=100):
        session = Session.objects.using(schema_editor.connection.alias).create(user_id=question.user_id)
        Question.objects.using(schema_editor.connection.alias).filter(pk=question.pk).update(session_id=session.pk)


class Migration(migrations.Migration):
    dependencies = [('cyber', '0003_chat_provider_deepseek_key')]
    operations = [
        migrations.CreateModel(name='CyberSession', fields=[('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)), ('created_at', models.DateTimeField(auto_now_add=True)), ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='accounts.user'))]),
        migrations.AddField(model_name='cyberquestion', name='session', field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, to='cyber.cybersession')),
        migrations.AddField(model_name='cyberquestion', name='outcome', field=models.CharField(max_length=24, null=True)),
        migrations.AddField(model_name='cyberquestion', name='context', field=models.JSONField(default=dict)),
        migrations.AddField(model_name='cyberquestion', name='deadline_at', field=models.DateTimeField(null=True)),
        migrations.AddField(model_name='cyberquestion', name='budget', field=models.JSONField(default=dict)),
        migrations.CreateModel(name='CyberTrace', fields=[('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')), ('stage', models.CharField(max_length=24)), ('expert', models.CharField(max_length=24, null=True)), ('tool', models.CharField(max_length=32, null=True)), ('hit_count', models.PositiveIntegerField(default=0)), ('elapsed_ms', models.PositiveIntegerField(default=0)), ('model', models.CharField(max_length=128, default='')), ('prompt_version', models.CharField(max_length=32, default='cyber-v2-1')), ('error_code', models.CharField(max_length=64, null=True)), ('created_at', models.DateTimeField(auto_now_add=True)), ('question', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='traces', to='cyber.cyberquestion'))]),
        migrations.RunPython(isolated_sessions, migrations.RunPython.noop),
        migrations.AddField(model_name='cybertrace', name='metrics', field=models.JSONField(default=list)),
        migrations.AddIndex(model_name='cybersession', index=models.Index(fields=['user', 'created_at'], name='cyber_session_user_idx')),
        migrations.AddIndex(model_name='cyberquestion', index=models.Index(fields=['session', 'created_at'], name='cyber_question_session_idx')),
        migrations.AddIndex(model_name='cybertrace', index=models.Index(fields=['question', 'created_at'], name='cyber_trace_question_idx')),
    ]
