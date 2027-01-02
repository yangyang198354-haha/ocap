"""仅用于管理后台的流程查询、人员资格和使用统计。"""
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone

from apps.accounts.directory import identity_label, person_refs, real_name_q
from apps.accounts.models import User
from apps.committee.effective import effective_q
from apps.committee.models import Seat
from apps.committee.services import CommitteeQuery
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.core.serializers import page_response

from .models import ApprovalFlow, ApprovalStep, FlowApprover, StepApprover


def members():
    """与 CommitteeQuery.is_member 使用相同任职口径，停用账号不能执行审批。"""
    return Seat.objects.filter(effective_q(timezone.localdate()), user__status="ACTIVE",
                               position__in=("CHAIR", "VICE_CHAIR", "MEMBER"))


def _people(ids, positions):
    refs = person_refs(ids)
    for uid, phone, account in User.objects.filter(pk__in=ids).values_list("id", "phone", "account_no"):
        refs[uid].update(phone=phone or None, account_no=account, eligible=uid in positions,
                         identity_label=identity_label(positions[uid]) if uid in positions else "已无审批资格")
    return refs


def _flows():
    return (ApprovalFlow.objects.annotate(
        usage_count=Count("instances"),
        pending_count=Count("instances", filter=Q(instances__status="PENDING")))
        .prefetch_related("steps__approvers", "approvers").order_by("id"))


def _serialize(flow, people):
    steps = []
    ids = set()
    for step in flow.steps.all():
        approvers = [people[a.user_id] for a in step.approvers.all()]
        ids.update(person["id"] for person in approvers)
        steps.append({"order": step.order, "name": step.name, "strategy": step.strategy,
                      "approver_count": len(approvers), "approvers": approvers})
    if not steps:
        ids.update(a.user_id for a in flow.approvers.all())
    return {
        "id": flow.id, "scope": flow.scope, "name": flow.name, "mode": flow.mode,
        "version": flow.updated_at.isoformat(), "is_active": flow.is_active,
        "step_count": len(steps), "steps": steps, "approvers": [people[uid] for uid in sorted(ids)],
        "usage_count": flow.usage_count, "pending_count": flow.pending_count,
    }


class FlowSerializer:
    def __init__(self, rows, many=False, context=None):
        rows = list(rows) if many else [rows]
        positions = context["positions"]
        ids = {a.user_id for f in rows for a in f.approvers.all()}
        ids.update(a.user_id for f in rows for s in f.steps.all() for a in s.approvers.all())
        if many:
            ids.update(positions)
        people = _people(ids, positions)
        self.data = [_serialize(f, people) for f in rows]
        if many:
            context["candidates"].extend(people[uid] for uid in positions)


def flow_view(flow):
    positions = dict(members().values_list("user_id", "position"))
    return FlowSerializer(_flows().get(pk=flow.pk), context={"positions": positions}).data[0]


def _review(positions, can_pass):
    # 旧流程仅有 FlowApprover，按一个或签步骤核对。不要把投票流程误判为空步骤。
    steps = ApprovalStep.objects.filter(flow_id=OuterRef("pk"))
    old = FlowApprover.objects.filter(flow_id=OuterRef("pk"))
    invalid = StepApprover.objects.filter(step__flow_id=OuterRef("pk")).exclude(user_id__in=positions)
    missing = Exists(steps.filter(approvers__isnull=True)) | Exists(invalid)
    legacy = ~Exists(steps) & (~Exists(old) | Exists(old.exclude(user_id__in=positions)))
    review = Q(mode="DESIGNATED") & (missing | legacy)
    if not can_pass:
        review |= Q(mode="HALF_MAJORITY")
    return review


def _search(q):
    users = User.objects.filter(real_name_q(q) | Q(account_no__icontains=q) | Q(phone__icontains=q)
                                | Q(nickname__icontains=q)).values("pk")
    return (Q(name__icontains=q)
            | Q(Exists(ApprovalStep.objects.filter(flow_id=OuterRef("pk"), name__icontains=q)))
            | Q(Exists(StepApprover.objects.filter(step__flow_id=OuterRef("pk"), user_id__in=users)))
            | Q(Exists(FlowApprover.objects.filter(flow_id=OuterRef("pk"), user_id__in=users))))


def flow_page(request):
    query = request.query_params
    qs = ApprovalFlow.objects.all()
    for field in ("scope", "mode"):
        if query.get(field):
            qs = qs.filter(**{field: query[field]})
    q = query.get("q", "").strip()
    if q:
        qs = qs.filter(_search(q))

    positions = dict(members().order_by("position", "user_id").values_list("user_id", "position"))
    mode = SystemConfig.get("vote.denominator_mode")
    denominator = CommitteeQuery.denominator_for_half_majority(mode)
    needed = denominator // 2 + 1
    voting = {"mode": mode, "denominator": denominator, "need_agree": needed,
              "eligible_count": len(positions), "can_pass": len(positions) >= needed}
    filters = {"active": Q(is_active=True), "inactive": Q(is_active=False),
               "review": _review(list(positions), voting["can_pass"])}
    bucket = query.get("bucket", "all")
    if bucket != "all" and bucket not in filters:
        raise ApiError("INVALID_QUERY", "无效的流程状态")
    counts = qs.aggregate(total=Count("pk"), **{
        key: Count("pk", filter=condition) for key, condition in filters.items()})
    counts["all"] = counts.pop("total")
    if bucket != "all":
        qs = qs.filter(filters[bucket])
    candidates = []
    response = page_response(_flows().filter(pk__in=qs.values("pk")), request, FlowSerializer,
                             positions=positions, candidates=candidates)
    response.data.update(counts=counts, members=candidates, voting=voting)
    return response
