"""保留原始编号，分阶段为存量用户生成唯一红枫号。"""
import secrets

from django.db import migrations, models

from apps.accounts.models import generate_maple_id


def populate(apps, schema_editor):
    users = apps.get_model("accounts", "User").objects.using(schema_editor.connection.alias)
    taken = set(users.exclude(maple_id=None).values_list("maple_id", flat=True))
    for pk in users.filter(maple_id=None).values_list("pk", flat=True).iterator():
        while True:
            value = "hf_" + "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(6))
            if value not in taken:
                break
        users.filter(pk=pk).update(maple_id=value)
        taken.add(value)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_authtoken_remember_kind")]
    operations = [
        migrations.CreateModel(name="RetiredMapleId", fields=[
            ("value", models.CharField(max_length=20, primary_key=True, serialize=False)),
        ]),
        migrations.AddField("user", "maple_changed_at", models.DateTimeField(blank=True, null=True)),
        migrations.AddField("user", "maple_id", models.CharField(max_length=20, null=True)),
        migrations.RunPython(populate, migrations.RunPython.noop),
        migrations.AlterField("user", "maple_id", models.CharField(
            default=generate_maple_id, max_length=20, unique=True)),
    ]
