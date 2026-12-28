"""投票视图（IFC-120/121/122）。"""
from collections import Counter
from datetime import timedelta

from django.db import transaction
from django.db.models import Case, Count, Exists, OuterRef, Q, Value, When
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.committee.services import CommitteeQuery
from apps.core.attachments import AttachmentService, linked_attachment_list, parse_attachment_ids
from apps.core.audit import AuditActor, AuditService
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.core.limits import POLL_OPTIONS_MAX, POLL_OPTIONS_MIN
from apps.core.permissions import IsChairOrVice, IsMember
from apps.core.serializers import page_response, participant_page
from apps.registry.models import RegistryUnit
from apps.registry.ordering import unit_sort_key
from apps.residency.housing import public_participants
from apps.residency.models import Membership

from .models import Participant, Poll, PollAnswer, PollResponse, Question
from .services import PollService


def poll_view(poll: Poll) -> dict:
    return {"id": poll.id, "kind": poll.kind, "title": poll.title, "description": poll.description,
            "survey_scope": poll.survey_scope, "participant_count": poll.participant_count,
            "deadline": poll.deadline, "status": poll.status, "created_at": poll.created_at,
            "creator_id": poll.creator_id, "question_count": poll.questions.count()}


class PollListCreateView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        PollService.close_due()
        qs = Poll.objects.order_by("-created_at", "-id")
        if request.query_params.get("home") == "1":
            return Response(_home_polls(qs, request.user))
        if request.query_params.get("kind") in dict(Poll.KINDS):
            qs = qs.filter(kind=request.query_params["kind"])
        if request.query_params.get("status") in dict(Poll.STATUSES):
            qs = qs.filter(status=request.query_params["status"])
        if request.query_params.get("mobile") == "1":
            return _mobile_polls(qs, request)
        return page_response(qs, request, PollSerializer)

    def post(self, request):
        if not CommitteeQuery.is_chair_or_vice(request.user.id):
            raise ApiError("FORBIDDEN", "需要主任或副主任身份", 403)
        data = request.data or {}
        title = str(data.get("title", "")).strip()
        if not (1 <= len(title) <= 200):
            raise ApiError("INVALID_VALUE", "标题须为 1~200 字符")
        description = str(data.get("description", ""))[:5000]
        try:
            deadline = parse_datetime(str(data.get("deadline", "")))
        except ValueError:  # DEF-025：日期不存在（如 2026-02-30T10:00）
            deadline = None
        if deadline is None:
            raise ApiError("INVALID_VALUE", "截止时间格式不正确")
        if deadline.tzinfo is None:
            deadline = timezone.make_aware(deadline)
        min_minutes = int(SystemConfig.get("vote.min_window_minutes"))
        if deadline < timezone.now() + timedelta(minutes=min_minutes):
            raise ApiError("VOTE_WINDOW_TOO_SHORT", f"投票窗口不得少于 {min_minutes} 分钟")
        questions = data.get("questions")
        normalized = _validate_questions(questions)
        attachment_ids = parse_attachment_ids(data.get("attachment_ids", []), "POLL")
        kind = str(data.get("kind") or "").upper()
        if kind not in {"REP_VOTE", "SURVEY"}:
            raise ApiError("INVALID_VALUE", "kind 必填且须为 REP_VOTE 或 SURVEY")
        scope = data.get("survey_scope")
        if kind == "SURVEY":
            if scope not in {"OWNERS_ONLY", "OWNERS_AND_RESIDENTS"}:
                raise ApiError("INVALID_VALUE", "survey_scope 必填")
        else:
            scope = None
        representative_ids: list[int] = []
        if kind == "REP_VOTE":
            representative_ids = sorted(set(CommitteeQuery.active_representative_ids()))
            if not representative_ids:
                raise ApiError("NO_REPRESENTATIVES", "尚无业主代表", 409)
        with transaction.atomic():
            poll = Poll.objects.create(creator=request.user, kind=kind, title=title,
                                       description=description, survey_scope=scope,
                                       deadline=deadline,
                                       participant_count=len(representative_ids) or None)
            if attachment_ids:
                AttachmentService.link(attachment_ids, linked_type="poll", linked_id=str(poll.pk),
                                       purpose="POLL", owner=request.user)
            for order, raw in enumerate(normalized):
                Question.objects.create(poll=poll, title=raw["title"], qtype=raw["qtype"],
                                        required=raw["required"], options=raw["options"], order=order)
            if representative_ids:
                Participant.objects.bulk_create([
                    Participant(poll=poll, user_id=user_id) for user_id in representative_ids
                ])
        AuditService.record(actor=AuditActor("MEMBER", request.user.id, request.user.identity_label),
                            action="POLL_CREATED", object_type="poll", object_id=str(poll.id),
                            result="SUCCESS")
        return Response(poll_detail_view(poll), status=status.HTTP_201_CREATED)


def _memberships(user, scope):
    roles = ["HEAD", "OWNER"]
    if scope == "OWNERS_AND_RESIDENTS":
        roles.append("RESIDENT")
    return Membership.objects.filter(user=user, ended_at__isnull=True, role__in=roles)


def _participation(qs, user):
    """按调查范围分别判断是否还有未提交的专有部分，先计算再分页。"""
    units = _memberships(user, "OWNERS_AND_RESIDENTS")
    owners = units.exclude(role="RESIDENT")
    responses = PollResponse.objects.filter(poll_id=OuterRef("pk"))
    # 内层从 Membership 跨两层引用当前 Poll，避免按每场调查查询。
    taken = PollResponse.objects.filter(poll_id=OuterRef(OuterRef("pk")),
                                        unit__isnull=False).values("unit_id")
    return qs.annotate(
        invited=Exists(Participant.objects.filter(poll_id=OuterRef("pk"), user=user)),
        responded=Case(
            When(kind="REP_VOTE", then=Exists(responses.filter(user=user))),
            When(survey_scope="OWNERS_AND_RESIDENTS", then=Exists(
                responses.filter(unit_id__in=units.values("unit_id")))),
            default=Exists(responses.filter(unit_id__in=owners.values("unit_id")))),
        available=Case(
            When(kind="REP_VOTE", then="invited"),
            When(survey_scope="OWNERS_AND_RESIDENTS", then=Exists(units.exclude(unit_id__in=taken))),
            default=Exists(owners.exclude(unit_id__in=taken))),
    )


def _home_polls(qs, user):
    """首页只传待办标记。多户未全部提交时仍可填写。"""
    fields = ("id", "title", "status", "kind", "deadline")
    active = _participation(qs.filter(status="OPEN"), user).order_by("deadline", "id")
    items = []
    for row in active.values(*fields, "responded", "available"):
        available = row.pop("available")
        if row["kind"] == "REP_VOTE" and not available:
            continue
        if row["kind"] == "SURVEY" and available:
            row["responded"] = False
        row["can_respond"] = available or row["responded"]
        items.append(row)
    closed = qs.filter(status="CLOSED")
    items.extend(closed.filter(kind="REP_VOTE").order_by("-deadline", "-id").values(*fields)[:3])
    return {"results": items, "has_history": closed.filter(kind="SURVEY").exists()}


def _mobile_polls(qs, request):
    user = request.user
    allowed = Q(kind="SURVEY")
    if CommitteeQuery.is_representative(user.id):
        allowed |= Q(kind="REP_VOTE", responded=False)
    qs = _participation(qs, user).annotate(
        can_respond=Case(When(allowed & Q(available=True, status="OPEN", deadline__gt=timezone.now()),
                              then=Value(True)), default=Value(False)),
    )
    if request.query_params.get("responded") == "1":
        qs = qs.filter(responded=True)
    pending = qs.filter(can_respond=True).count()
    qs = qs.annotate(priority=Case(When(can_respond=True, then=Value(0)), default=Value(1)),
                     question_total=Count("questions"))
    qs = qs.order_by("priority", "deadline", "id") if request.query_params.get("status") == "OPEN" else qs.order_by("-deadline", "-id")
    response = page_response(qs, request, MobilePollSerializer)
    response.data["pending_count"] = pending
    response["Cache-Control"] = "no-store"
    return response


class MobilePollSerializer:
    def __init__(self, rows, many, context):
        self.data = [{"id": p.id, "title": p.title, "kind": p.kind, "status": p.status,
                      "deadline": p.deadline, "survey_scope": p.survey_scope,
                      "question_count": p.question_total, "responded": p.responded,
                      "can_respond": p.can_respond} for p in rows]


class PollSerializer:
    def __init__(self, rows, many=False, context=None):
        rows = rows if many else [rows]
        self.data = [poll_view(r) for r in rows]


def _validate_questions(questions) -> list[dict]:
    if not isinstance(questions, list) or not questions:
        raise ApiError("INVALID_VALUE", "至少需要一个题目")
    if len(questions) > int(SystemConfig.get("poll.max_questions")):
        raise ApiError("INVALID_VALUE", "题目数量超过上限")
    normalized = []
    for raw in questions:
        if not isinstance(raw, dict) or not str(raw.get("title", "")).strip():
            raise ApiError("INVALID_VALUE", "题目文本不能为空")
        qtype = str(raw.get("qtype") or "SINGLE").upper()
        if qtype not in {"AGREE_OPPOSE_ABSTAIN", "SCORE", "SINGLE", "MULTI", "TEXT"}:
            raise ApiError("INVALID_VALUE", "题型不合法")
        if qtype in {"SINGLE", "MULTI"}:
            options = raw.get("options")
            if not isinstance(options, list) or not (POLL_OPTIONS_MIN <= len(options) <= POLL_OPTIONS_MAX):
                raise ApiError("INVALID_VALUE", "每个题目需要 2~10 个选项")
            for opt in options:
                if not isinstance(opt, str) or not opt.strip():
                    raise ApiError("INVALID_VALUE", "选项须为非空字符串")
            options = [str(o).strip() for o in options]
        else:
            options = []
        normalized.append({"title": str(raw["title"]).strip(), "qtype": qtype,
                           "required": bool(raw.get("required", True)), "options": options})
    return normalized


class PollDetailView(APIView):
    permission_classes = [IsMember]

    def get(self, request, poll_id: int):
        PollService.close_due()
        poll = Poll.objects.filter(id=poll_id).first()
        if poll is None:
            raise ApiError("NOT_FOUND", "投票不存在", 404)
        data = poll_detail_view(poll, viewer=request.user)
        if poll.status == "CLOSED" and request.query_params.get("sync") == "1":
            # 主体和本人作答也参与版本校验，不按投票编号共享个人结果。
            from django.utils.crypto import salted_hmac
            from rest_framework.renderers import JSONRenderer
            revision = salted_hmac(f"closed.poll.{request.user.pk}", JSONRenderer().render(data),
                                   algorithm="sha256").hexdigest()[:24]
            if request.query_params.get("known") == revision:
                return Response({"unchanged": True, "revision": revision})
            data["revision"] = revision
        return Response(data, headers={"Cache-Control": "private, no-store"})


def _answers(response):
    return [{"question_id": a.question_id, "value": a.value} for a in response.answers.all()]


def _survey_units(poll, viewer):
    memberships = list(_memberships(viewer, poll.survey_scope).select_related("unit"))
    responses = {r.unit_id: r for r in poll.responses.filter(
        unit_id__in=[m.unit_id for m in memberships]).select_related("user").prefetch_related("answers")}
    units = []
    for m in memberships:
        response = responses.get(m.unit_id)
        item = {"unit_id": m.unit_id, "specific_part": m.unit.specific_part,
                "responded": response is not None}
        if response and (m.role in ("HEAD", "OWNER") or response.user_id == viewer.pk):
            author = response.user
            item["response"] = {
                "mine": author.pk == viewer.pk,
                "submitted_by": f"{author.nickname}（{author.maple_id}）" if author.nickname else author.maple_id,
                "submitted_at": response.submitted_at, "answers": _answers(response),
            }
        units.append(item)
    return units


def poll_detail_view(poll: Poll, viewer=None) -> dict:
    data = {**poll_view(poll), "questions": [{
        "id": q.id, "title": q.title, "qtype": q.qtype, "required": q.required, "options": q.options,
    } for q in poll.questions.all()]}
    data["creator_name"] = poll.creator.nickname or poll.creator.identity_label
    data["attachments"] = linked_attachment_list("poll", poll.pk)
    if viewer is not None:
        if poll.kind == "SURVEY":
            units = data["units"] = _survey_units(poll, viewer)
            data["can_respond"] = poll.status == "OPEN" and any(not u["responded"] for u in units)
            if len(units) == 1 and units[0].get("response", {}).get("mine"):
                data["my_response"] = units[0]["response"]["answers"]
        else:
            data["can_respond"] = (CommitteeQuery.is_representative(viewer.id)
                                   and poll.participants.filter(user=viewer).exists())
            response = poll.responses.filter(user=viewer).first()
            if response is not None:
                data["my_response"] = _answers(response)
        if poll.status == "CLOSED":
            data["results"] = PollService.results(poll)
    return data


def _survey_unit_id(poll, user, data):
    allowed = _memberships(user, poll.survey_scope)
    if "unit_id" in data:
        unit_id = data["unit_id"]
        if type(unit_id) is not int or not 0 < unit_id < 2**63:
            raise ApiError("INVALID_VALUE", "专有部分编号无效")
        allowed = allowed.filter(unit_id=unit_id)
    ids = list(allowed.values_list("unit_id", flat=True)[:2])
    if not ids:
        raise ApiError("FORBIDDEN", "无权为该专有部分提交意见", 403)
    if len(ids) != 1:
        raise ApiError("INVALID_VALUE", "请选择要提交意见的专有部分")
    return ids[0]


class PollResponseView(APIView):
    # DEF-004：调查面向产权业主/同住人，代表投票面向发起时快照的业主代表。
    permission_classes = [IsMember]

    def post(self, request, poll_id: int):
        poll = Poll.objects.filter(id=poll_id).first()
        if poll is None:
            raise ApiError("NOT_FOUND", "投票不存在", 404)
        if poll.status != "OPEN" or poll.deadline <= timezone.now():
            raise ApiError("POLL_CLOSED", "投票已截止", 409)
        if poll.kind == "REP_VOTE":
            if not CommitteeQuery.is_representative(request.user.id):
                raise ApiError("FORBIDDEN", "需要业主代表身份", 403)
            if not poll.participants.filter(user=request.user).exists():
                raise ApiError("FORBIDDEN", "不在本次投票参与人名单内", 403)
            unit_id = None
            key = {"user": request.user, "account_slot": 1}
            duplicate = "已提交过投票"
        else:
            unit_id = _survey_unit_id(poll, request.user, request.data or {})
            key = {"unit_id": unit_id}
            duplicate = "本专有部分已提交意见，不能重复提交"
        if poll.responses.filter(**key).exists():
            raise ApiError("ALREADY_VOTED", duplicate, 409)
        answers = (request.data or {}).get("answers")
        if not isinstance(answers, list):
            raise ApiError("INVALID_VALUE", "answers 不合法")
        questions = {q.id: q for q in poll.questions.all()}
        chosen: dict[int, str] = {}
        for raw in answers:
            try:
                question_id = int(raw.get("question_id"))
            except (TypeError, ValueError) as exc:
                raise ApiError("INVALID_VALUE", "question_id 不合法") from exc
            question = questions.get(question_id)
            if question is None:
                raise ApiError("INVALID_VALUE", "题目不属于该投票")
            if question_id in chosen:
                raise ApiError("INVALID_VALUE", "同一题目重复作答")
            value = str(raw.get("value", "")).strip()
            if not value:
                raise ApiError("INVALID_VALUE", "答案不能为空")
            if question.qtype == "AGREE_OPPOSE_ABSTAIN":
                if value not in {"AGREE", "DISAGREE", "ABSTAIN"}:
                    raise ApiError("INVALID_VALUE", "答案须为 AGREE/DISAGREE/ABSTAIN")
            elif question.qtype == "SINGLE":
                if value not in question.options:
                    raise ApiError("INVALID_VALUE", "选项不合法")
            elif question.qtype == "MULTI":
                selected = [str(v).strip() for v in (raw.get("value") or [])]
                if not selected or any(v not in question.options for v in selected):
                    raise ApiError("INVALID_VALUE", "选项不合法")
                value = ",".join(selected)
            elif question.qtype == "SCORE":
                try:
                    score = int(value)
                except ValueError:
                    raise ApiError("INVALID_VALUE", "打分须为整数") from None
                if score < 1 or score > 5:  # AC-055-02
                    raise ApiError("INVALID_VALUE", "打分须在 1~5 之间")
            chosen[question_id] = value
        required_ids = {q.id for q in questions.values() if q.required}
        if not required_ids.issubset(chosen.keys()):
            raise ApiError("INVALID_VALUE", "须回答所有必答题")
        with transaction.atomic():
            # 同时提交时由数据库唯一约束兜底。
            response, created = poll.responses.get_or_create(
                **key, defaults={"user": request.user, "account_slot": 1 if unit_id is None else None})
            if not created:
                raise ApiError("ALREADY_VOTED", duplicate, 409)
            PollAnswer.objects.bulk_create([
                PollAnswer(response=response, question=questions[qid], value=val)
                for qid, val in chosen.items()
            ])
            Participant.objects.get_or_create(poll=poll, user=request.user)
        AuditService.record(actor=AuditActor("MEMBER", request.user.id, request.user.identity_label),
                            action="POLL_VOTED", object_type="poll", object_id=str(poll.id),
                            result="SUCCESS")
        return Response({"submitted_at": response.submitted_at}, status=status.HTTP_201_CREATED)


class PollParticipantsView(APIView):
    """截止后按活动类型返回实际提交者或专有部分。专有部分不按提交先后排序。"""
    permission_classes = [IsMember]

    def get(self, request, poll_id):
        PollService.close_due()
        poll = Poll.objects.filter(pk=poll_id).first()
        if poll is None:
            raise ApiError("NOT_FOUND", "投票不存在", 404)
        if poll.status != "CLOSED":
            raise ApiError("NOT_CLOSED", "截止后才可查看参与名单", 409)
        if poll.kind == "REP_VOTE":
            rows = poll.responses.select_related("user").order_by("submitted_at", "pk")
            rows, pagination = participant_page(rows, request.query_params)
            results = public_participants((r.user, r.submitted_at) for r in rows)
        else:
            units = RegistryUnit.objects.filter(pk__in=poll.responses.values("unit_id"))
            building = request.query_params.get("building")
            if building:
                units = units.filter(building=building)
            ordered = sorted(units.order_by(), key=lambda u: unit_sort_key(
                u.building, u.unit_no, u.floor, u.room, u.pk))
            rows, pagination = participant_page(ordered, request.query_params)
            if pagination and not building and pagination["page"] == 1:
                counts = Counter(unit.building for unit in ordered)
                pagination["buildings"] = [{"value": key, "count": n} for key, n in counts.items()]
            results = [{"building": u.building, "specific_part": u.specific_part} for u in rows]
        return Response({"kind": poll.kind, "count": len(results), "results": results, **pagination},
                        headers={"Cache-Control": "private, no-store"})


class PollResultView(APIView):
    permission_classes = [IsMember]

    def get(self, request, poll_id: int):
        PollService.close_due()
        poll = Poll.objects.filter(id=poll_id).first()
        if poll is None:
            raise ApiError("NOT_FOUND", "投票不存在", 404)
        if poll.status != "CLOSED":  # REQ-FUNC-047：截止前任何人（含发起人）不可见结果
            raise ApiError("NOT_CLOSED", "投票尚未截止", 409)
        return Response({"id": poll.id, "status": poll.status,
                         "results": PollService.results(poll)})


_ = IsChairOrVice
