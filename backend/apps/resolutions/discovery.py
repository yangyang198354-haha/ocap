"""小程序公开决议目录。先在各来源限制可见范围，再合并排序、分页。"""
from django.db.models import Case, Count, Exists, F, OuterRef, Q, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.approval.models import ApprovalAction, ApprovalInstance, ApprovalStepState
from apps.approval.services import ApprovalEngine
from apps.committee.services import CommitteeQuery
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.core.serializers import page_response
from apps.polls.models import Poll
from apps.polls.services import PollService

from .models import Resolution, Vote
from .services import vote_stats


def _assigned(user):
    """仅当前步骤、尚未处理的指定审批人。"""
    done = ApprovalAction.objects.filter(instance_id=OuterRef("instance_id"),
                                         step_order=OuterRef("step_order"), actor=user,
                                         action__in=["APPROVE", "REJECT"])
    steps = ApprovalStepState.objects.filter(
        instance__subject_type="resolution", instance__status="PENDING",
        step_order=F("instance__current_step_order"), status="ACTIVE"
    ).exclude(Exists(done)).values_list("instance__subject_id", "approver_ids")
    return [pk for pk, ids in steps if user.pk in (ids or [])]


def vote_rule(row, base, mode):
    result = row.result or {}
    if row.status in ("REJECTED", "APPROVED"):
        base = result.get("denominator", base)
        mode = result.get("denominator_mode")
    return {"base": base, "mode": mode, "required": base // 2 + 1 if isinstance(base, int) else None}


def detail_for_viewer(row, data, user):
    if row.approval_mode == "HALF_MAJORITY":
        voted = row.votes.filter(revision=row.revision, voter=user).exists()
        closed = not row.vote_deadline or row.vote_deadline <= timezone.now()
        data.update(
            has_voted=voted, deadline_passed=closed,
            can_vote=row.status == "PENDING" and not voted and not closed and CommitteeQuery.is_member(user.id),
            rule=vote_rule(row, data["participation"]["expected"], SystemConfig.get("vote.denominator_mode")),
        )
    if data.get("approval_instance_id"):
        instance = ApprovalInstance.objects.get(pk=data["approval_instance_id"])
        data["submitted_at"] = instance.submitted_at
        if not ApprovalEngine.can_view(instance, user):
            data["approval_instance_id"] = None
        elif row.approval_mode == "DESIGNATED":
            data["can_decide"] = ApprovalEngine.timeline(instance.id, user)["can_decide"]
    # 公开历史的后续版本可能仍在指定审批中。
    if data["reopened_by_id"] and row.initiator_id != user.id and not CommitteeQuery.is_member(user.id):
        if not Resolution.objects.filter(public_condition(), pk=data["reopened_by_id"]).exists():
            data["reopened_by_id"] = None
    return data


def public_condition():
    return Q(status__in=["APPROVED", "REJECTED"]) | Q(status="PENDING", approval_mode="HALF_MAJORITY")


class FeedPage:
    def __init__(self, rows, many, context):
        keys = list(rows)
        committee = list(context["committee"].filter(pk__in=[r["id"] for r in keys if not r["src"]]))
        stats = vote_stats(committee)
        # 仅进行中的集体表决需要叠放头像，完整名单按需加载。
        previews = {}
        running = [r.pk for r in committee if r.status == "PENDING" and r.approval_mode == "HALF_MAJORITY"]
        voters = (Vote.objects.filter(resolution_id__in=running, revision=F("resolution__revision"))
                  .select_related("voter").only("resolution_id", "voter__avatar_attachment_id", "voter__nickname")
                  .order_by("voted_at", "id"))
        for vote in voters:
            people = previews.setdefault(vote.resolution_id, [])
            if len(people) < 3:
                people.append({"avatar_url": vote.voter.avatar_url, "display_name": vote.voter.nickname})
        items = {}
        for r in committee:
            item = {"id": r.id, "title": r.title, "source": "COMMITTEE", "status": r.status,
                    "created_at": r.created_at, "decided_at": r.decided_at, "revision": r.revision,
                    "approval_mode": r.approval_mode, "vote_deadline": r.vote_deadline,
                    "can_handle": r.actionable}
            if r.approval_mode == "HALF_MAJORITY":
                counts = stats[r.id]
                item["participant_preview"] = previews.get(r.id, [])
                item["vote_counts"] = {k: counts[k] for k in ("agree", "disagree", "abstain")}
                item["participation"] = {"voted": counts["voted"],
                                         "expected": (r.result or {}).get("denominator", context["base"])}
            items[(0, r.pk)] = item
        polls = context["polls"].filter(pk__in=[r["id"] for r in keys if r["src"]])
        for p in polls.annotate(responses_total=Count("responses")):
            items[(1, p.pk)] = {"id": p.pk, "title": p.title, "source": "REPRESENTATIVE",
                                "status": "CLOSED", "deadline": p.deadline, "created_at": p.created_at,
                                "response_count": p.responses_total}
        self.data = [dict(items[(k["src"], k["id"])], sort_at=k["sort_at"]) for k in keys
                     if (k["src"], k["id"]) in items]


def discovery(request, scope):
    params, user = request.query_params, request.user
    if scope not in ("public", "mine", "todo"):
        raise ApiError("INVALID_QUERY", "决议范围无效")
    member = CommitteeQuery.is_member(user.id)
    voted = Vote.objects.filter(resolution_id=OuterRef("pk"), revision=OuterRef("revision"), voter=user)
    actionable = (Q(status="PENDING", approval_mode="HALF_MAJORITY", vote_deadline__gt=timezone.now())
                  & ~Exists(voted)) | Q(status="PENDING", approval_mode="DESIGNATED",
                                       pk__in=_assigned(user) if member else [])
    committee = Resolution.objects.annotate(
        actionable=Case(When(actionable, then=Value(True)), default=Value(False)) if member else Value(False),
        running=Case(When(status="PENDING", then=Value(1)), default=Value(0)),
        sort_at=Case(When(status="PENDING", revision__gt=1, then=F("updated_at")),
                     When(status="PENDING", then=F("created_at")),
                     default=Coalesce("decided_at", "created_at")), src=Value(0))
    pending = committee.filter(actionable=True).count() if member else 0
    mine = committee.filter(initiator=user)
    polls = Poll.objects.filter(kind="REP_VOTE", status="CLOSED").annotate(
        running=Value(0), sort_at=F("deadline"), src=Value(1))
    source = params.get("source")
    if scope == "public":
        committee = committee.filter(public_condition())
        if source != "COMMITTEE":
            PollService.close_due()
    else:
        committee = mine if scope == "mine" else committee.filter(actionable=True)
    if source == "REPRESENTATIVE":
        committee = committee.none()
    if scope != "public" or source == "COMMITTEE":
        polls = polls.none()
    text = params.get("q", "").strip()[:80]
    if text:
        committee = committee.filter(Q(title__icontains=text) | Q(content__icontains=text))
        polls = polls.filter(Q(title__icontains=text) | Q(description__icontains=text))
    status = params.get("status")
    if status:
        committee, polls = committee.filter(status=status), polls.filter(status=status)
    years = set(committee.dates("sort_at", "year")) | set(polls.dates("sort_at", "year"))
    year = params.get("year")
    if year:
        if not year.isdecimal() or len(year) != 4 or not 1000 <= int(year) <= 9998:
            raise ApiError("INVALID_QUERY", "年份格式不正确")
        committee, polls = committee.filter(sort_at__year=year), polls.filter(sort_at__year=year)
    fields = ("id", "running", "sort_at", "src")
    keys = committee.order_by().values(*fields).union(polls.order_by().values(*fields), all=True)
    mode = SystemConfig.get("vote.denominator_mode")
    base = CommitteeQuery.denominator_for_half_majority(mode)
    response = page_response(keys.order_by("-running", "-sort_at", "src", "-id"), request, FeedPage,
                             committee=committee, polls=polls, base=base)
    response.data.update(discovery=True, todo_count=pending, has_mine=mine.exists(),
                         years=sorted([d.year for d in years], reverse=True),
                         rule={"mode": mode, "base": base, "required": base // 2 + 1})
    if scope == "public":
        response.data["running_count"] = committee.filter(status="PENDING").count()
    response["Cache-Control"] = "no-store"
    return response
