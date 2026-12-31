"""保留原累计次数作为基数。仅为新登录写明细，不从旧令牌推算事件。"""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_login_activity")]

    operations = [
        migrations.CreateModel(
            name="LoginEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False,
                                           verbose_name="ID")),
                ("occurred_at", models.DateTimeField()),
                ("client", models.CharField(max_length=12)),
                ("method", models.CharField(max_length=16)),
                ("user", models.ForeignKey(on_delete=models.CASCADE, related_name="login_events",
                                           to="accounts.user")),
            ],
        ),
        migrations.RemoveField(model_name="user", name="login_history_partial"),
    ]
