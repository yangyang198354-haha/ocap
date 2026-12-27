"""历史令牌会随注销、过期或换发而消失，存量用户的统计只能作为参考。"""
from django.db import migrations, models
from django.db.models import Count, Max


def backfill(apps, schema_editor):
    alias = schema_editor.connection.alias
    users = apps.get_model("accounts", "User").objects.using(alias)
    tokens = apps.get_model("accounts", "AuthToken").objects.using(alias)
    users.update(login_history_partial=True)
    users.filter(last_login_at__isnull=False).update(
        login_count=1, last_active_at=models.F("last_login_at"))
    sessions = (tokens.filter(principal="MEMBER", user_id__isnull=False)
                .values("user_id").annotate(total=Count("pk"), latest=Max("created_at"),
                                           active=Max("last_active_at"), recorded=Max("user__last_login_at")))
    for row in sessions.iterator():
        # 旧版密码及短信登录也会生成令牌，不能再叠加一次；不猜测终端或登录方式。
        latest = max(t for t in (row["latest"], row["recorded"]) if t)
        users.filter(pk=row["user_id"]).update(
            last_login_at=latest, last_active_at=max(latest, row["active"]), login_count=row["total"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_maple_id")]
    operations = [
        migrations.AddField("user", "last_active_at", models.DateTimeField(blank=True, null=True)),
        migrations.AddField("user", "login_count", models.PositiveBigIntegerField(default=0)),
        migrations.AddField("user", "login_history_partial", models.BooleanField(default=False)),
        migrations.AddField("user", "last_login_client", models.CharField(blank=True, max_length=12)),
        migrations.AddField("user", "last_login_method", models.CharField(blank=True, max_length=16)),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
