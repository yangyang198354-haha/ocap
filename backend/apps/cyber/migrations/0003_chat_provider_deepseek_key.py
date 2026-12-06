"""Add independent chat provider selection; preserve existing Ark credentials."""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("cyber", "0002_cyberprovidersetting_cyberconfigaudit")]
    operations = [
        migrations.AddField(model_name="cyberprovidersetting", name="chat_provider",
                            field=models.CharField(max_length=16, default="doubao", choices=[("doubao", "豆包"), ("deepseek", "DeepSeek")])),
        migrations.AddField(model_name="cyberprovidersetting", name="deepseek_api_key",
                            field=models.TextField(blank=True, default="")),
    ]
