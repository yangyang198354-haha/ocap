from django.db import migrations, models


def seed(apps, schema_editor):
    Category = apps.get_model("ledger", "LedgerCategory")
    Category.objects.using(schema_editor.connection.alias).bulk_create([
        Category(direction=direction, name=name, position=i)
        for direction, names in {
            "EXPENSE": ["办公及日常费用","公共设施维修","委员工作补贴","志愿者补贴","银行手续费","活动室建设","宣传物料","诉讼与公证","业主大会与换届选举","财务审计","电子签名及信息化"],
            "INCOME": ["利息收入","公共收益","诉讼费返还","履约保证金","期初结转","活动室收入","费用退回","业主捐赠","备用金交回","废旧物资处置"],
        }.items()
        for i, name in enumerate(names)
    ])


class Migration(migrations.Migration):
    dependencies = [("ledger", "0008_historical_expense_approval")]
    operations = [
        migrations.CreateModel(
            name="LedgerCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("direction", models.CharField(max_length=8, choices=[("INCOME", "收入"), ("EXPENSE", "支出")])),
                ("name", models.CharField(max_length=32)),
                ("position", models.PositiveIntegerField()),
                ("enabled", models.BooleanField(default=True)),
            ],
            options={"ordering": ["direction", "position", "id"],
                     "constraints": [models.UniqueConstraint(fields=["direction", "name"], name="ledger_category_name")]},
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
