from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('cyber', '0005_langgraph_orchestration')]
    operations = [migrations.AddField(model_name='cybertrace', name='details', field=models.JSONField(default=dict))]
