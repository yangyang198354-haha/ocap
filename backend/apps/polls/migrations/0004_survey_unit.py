"""按提交时的有效身份回填。不能确定归属或同户重复的旧记录保留原文，不向其他人披露。"""
from django.db import migrations, models
from django.db.migrations.exceptions import IrreversibleError
from django.db.models import Q


def backfill_units(apps, schema_editor):
    db = schema_editor.connection.alias
    Response = apps.get_model("polls", "PollResponse")
    Membership = apps.get_model("residency", "Membership")
    surveys = Response.objects.using(db).filter(poll__kind="SURVEY")
    surveys.update(account_slot=None)
    taken = set()
    for row in surveys.select_related("poll").order_by("submitted_at", "pk").iterator():
        roles = ["HEAD", "OWNER"]
        if row.poll.survey_scope == "OWNERS_AND_RESIDENTS":
            roles.append("RESIDENT")
        units = list(Membership.objects.using(db).filter(
            Q(ended_at__isnull=True) | Q(ended_at__gt=row.submitted_at),
            user_id=row.user_id, role__in=roles, certified_at__lte=row.submitted_at,
        ).order_by().values_list("unit_id", flat=True).distinct()[:2])
        if len(units) == 1 and (row.poll_id, units[0]) not in taken:
            surveys.filter(pk=row.pk).update(unit_id=units[0])
            taken.add((row.poll_id, units[0]))


def guard_rollback(apps, schema_editor):
    # 旧表既不能保存专有部分归属，也不能容纳同一账号在同一活动的多份反馈。
    responses = apps.get_model("polls", "PollResponse").objects.using(schema_editor.connection.alias)
    if responses.filter(unit_id__isnull=False).exists() or (
        responses.values("poll_id", "user_id").annotate(n=models.Count("pk")).filter(n__gt=1).exists()
    ):
        raise IrreversibleError("已有专有部分关联或同账号多份反馈，不能无损回退到按账号提交。")


class Migration(migrations.Migration):
    dependencies = [
        ("polls", "0003_poll_question_title_value"),
        ("residency", "0006_appeal_center"),
        ("registry", "0005_regenerate_specific_part"),
    ]

    operations = [
        migrations.AddField("pollresponse", "unit", models.ForeignKey(
            "registry.RegistryUnit", null=True, blank=True, on_delete=models.PROTECT)),
        migrations.AddField("pollresponse", "account_slot", models.SmallIntegerField(
            null=True, blank=True, default=1)),
        migrations.AddConstraint("pollresponse", models.UniqueConstraint(
            fields=["poll", "unit"], name="uniq_poll_unit_response")),
        migrations.AddConstraint("pollresponse", models.UniqueConstraint(
            fields=["poll", "user", "account_slot"], name="uniq_poll_account_response")),
        migrations.RemoveConstraint("pollresponse", "uniq_poll_response"),
        # 产生同账号多户答卷后无法无损恢复旧约束。
        migrations.RunPython(backfill_units, guard_rollback),
    ]
