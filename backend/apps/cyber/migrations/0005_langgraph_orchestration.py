# MOD-457: handwritten bounded graph metadata storage.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies=[('cyber','0004_orchestration_sessions')]
    operations=[migrations.AddField(model_name='cyberquestion',name='orchestration',field=models.JSONField(default=dict))]
