"""首页按需版本检查。只在 /me?sync=1 启用，旧客户端不增加查询。"""
import json

from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Count, Max, Min, Q
from django.utils import timezone
from django.utils.crypto import salted_hmac

from apps.approval.models import ApprovalAction, ApprovalInstance
from apps.claims.models import Claim
from apps.content.posts import PostService
from apps.content.covers import COVER_CACHE_VERSION
from apps.ledger.models import LedgerAccount, LedgerEntry
from apps.polls.models import Participant, Poll, PollResponse
from apps.residency.models import ResidentApplication
from apps.resolutions.discovery import public_condition
from apps.resolutions.models import Resolution, Vote


def version(*parts):
    data = json.dumps(parts, cls=DjangoJSONEncoder, sort_keys=True, separators=(",", ":"))
    return salted_hmac("mini.home.v1", data, algorithm="sha256").hexdigest()[:24]


def snapshot(user, me, known):
    identity = me["identities"]
    role = (identity["committee"] or {}).get("position")
    scope = version(user.pk, identity)
    now = timezone.now()
    # 到期边界也会改变列表，即使后台定时任务还没有写入状态。
    polls = Poll.objects.aggregate(last=Max("pk"), closed=Max("closed_at"), count=Count("pk"))
    due = Poll.objects.filter(status="OPEN", deadline__gt=now).aggregate(next=Min("deadline"))
    owners = [row["unit_id"] for row in identity["units"] if row["role"] in ("OWNER", "HEAD")]
    residents = [row["unit_id"] for row in identity["units"] if row["role"] == "RESIDENT"]
    responses = PollResponse.objects.filter(
        Q(user=user) | Q(unit_id__in=owners)
        | Q(unit_id__in=residents, poll__survey_scope="OWNERS_AND_RESIDENTS")
    ).aggregate(last=Max("pk"), n=Count("pk"))
    public = Resolution.objects.filter(public_condition())
    resolutions = public.aggregate(n=Count("pk"), last=Max("updated_at"), decision=Max("decided_at"))
    info = list(PostService.member_queryset().values_list("id", "updated_at", "published_at", "title", "publication")[:3])
    versions = {
        "profile": version(me),
        "permissions": scope,
        "theme": user.theme_key,
        "info": version(info, COVER_CACHE_VERSION),
        "resolutions": version(resolutions, polls, due),
        "polls": version(polls, due, scope, responses,
                         Participant.objects.filter(user=user).aggregate(last=Max("pk"), n=Count("pk"))),
        "finance": version(timezone.localdate(), LedgerAccount.objects.aggregate(last=Max("updated_at")),
                           LedgerEntry.objects.aggregate(last=Max("pk")),
                           LedgerEntry.objects.filter(status="VOIDED").aggregate(void=Max("voided_at"))),
    }
    if owners:
        versions["housing"] = version(scope, ResidentApplication.objects.filter(unit_id__in=owners).aggregate(
            last=Max("pk"), decision=Max("decided_at"), withdrawal=Max("withdrawn_at")))
    if role in ("CHAIR", "VICE_CHAIR", "MEMBER"):
        versions["approvals"] = version(
            ApprovalAction.objects.aggregate(last=Max("pk")),
            ApprovalInstance.objects.aggregate(last=Max("pk"), decision=Max("decided_at")),
            Claim.objects.filter(submitter=user).aggregate(last=Max("updated_at")),
            Resolution.objects.aggregate(last=Max("updated_at")), Vote.objects.aggregate(last=Max("pk")))
    return {"sync": versions, **({} if known == versions["profile"] else me)}
