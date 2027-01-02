"""业委会视图（IFC-060/061）。"""
import re
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, NotFound
from apps.core.permissions import IsAdmin
from apps.core.serializers import page_response
from apps.registry.models import RegistryOwner, RegistryPhone
from apps.residency.models import Membership
from apps.residency.services import MembershipService

from .effective import effective_q, is_effective
from .binding import SeatBinding
from .models import CommitteeConfig, Seat
from .services import CAP_FIELDS, CommitteeCommands, CommitteeQuery

from django.utils.dateparse import parse_date

TERM_START_MAX_DAYS = 5 * 366  # 开始日上界：今天起约 5 年（OQ-04，待用户确认）

ENDED_STATUSES = ("REVOKED", "EXPIRED", "INVALIDATED", "REPLACED", "MERGED")


def seat_view(seat: Seat, holder_detail: dict | None = None) -> dict:
    user = seat.user
    is_registry_holder = bool(seat.holder_owner_id or seat.holder_name)
    if user is None:
        bind_state = "CONFLICT" if seat.bind_conflict_at else "PENDING_BIND"
    else:
        bind_state = "BOUND"
    detail = holder_detail if holder_detail is not None else _holder_detail_single(seat)
    return {
        "id": seat.id, "position": seat.position,
        "user": ({"id": user.id, "account_no": user.identity_label, "nickname": user.nickname,
                  "phone": user.phone or None} if user is not None else None),
        "term_start": seat.term_start, "term_end": seat.term_end, "status": seat.status,
        "end_reason": seat.end_reason, "ended_at": timezone.localtime(seat.ended_at) if seat.ended_at else None,
        "effective": is_effective(seat, timezone.localdate()),
        # IFC-349：持有人信息；不含手机号
        "holder": {"kind": "REGISTRY_OWNER" if is_registry_holder else "USER",
                   "unit_text": seat.holder_unit_text or None, "owner_name": seat.holder_name or None},
        "holder_detail": detail,
        "bind_state": bind_state,
    }


def _holder_detail_single(seat: Seat) -> dict:
    """MOD-157：单个席位的持有人分列信息（详情/新建响应使用）。"""
    membership = None
    if seat.user_id:
        membership = (Membership.objects.filter(
            user_id=seat.user_id, ended_at__isnull=True, role__in=("HEAD", "OWNER"),
        ).select_related("unit", "registry_owner").order_by("-id").first())
    owner = seat.holder_owner if seat.holder_owner_id else None
    return _build_holder_detail(seat, membership, owner)


def _holder_details(seats: list) -> dict[int, dict]:
    """MOD-157：批量构造持有人明细，避免列表 N+1（M-SA-010）。"""
    user_ids = [s.user_id for s in seats if s.user_id]
    memberships = {}
    if user_ids:
        for m in (Membership.objects.filter(
                user_id__in=user_ids, ended_at__isnull=True, role__in=("HEAD", "OWNER"),
        ).select_related("unit", "registry_owner").prefetch_related("unit__owners__phones")
                .order_by("-id")):
            memberships.setdefault(m.user_id, m)
    owner_ids = [s.holder_owner_id for s in seats if s.holder_owner_id]
    owner_phones = {}
    if owner_ids:
        for row in RegistryPhone.objects.filter(owner_id__in=owner_ids).values("owner_id", "phone"):
            owner_phones.setdefault(row["owner_id"], row["phone"])
    return {s.id: _build_holder_detail(s, memberships.get(s.user_id), s.holder_owner,
                                       owner_phones.get(s.holder_owner_id, ""))
            for s in seats}


def _certified_real_name(membership, phone: str | None) -> str | None:
    """已绑定用户的实名：先取认证关联的清册业主，再按手机号命中（与身份页同口径，兼容未回填的历史记录）。"""
    if membership is None:
        return None
    owner = membership.registry_owner if membership.registry_owner_id else None
    if owner is not None and owner.name:
        return owner.name
    if not phone:
        return None
    for candidate in membership.unit.owners.all():
        if candidate.name and any(p.phone == phone for p in candidate.phones.all()):
            return candidate.name
    return None


def _build_holder_detail(seat: Seat, membership, owner, owner_phone=None) -> dict:
    from apps.registry import display as registry_display

    # 登记时指定的房屋优先，避免一人多房时展示最近认证的另一套房。
    unit = owner.unit if owner is not None else (membership.unit if membership is not None else None)
    if seat.holder_unit_text and unit and unit.specific_part != seat.holder_unit_text:
        unit = None
    name = None
    if owner is not None:
        name = owner.name or None
    if name is None and seat.holder_name:
        name = seat.holder_name
    if name is None and seat.user is not None:  # 按用户授予的席位无清册快照：回退到认证实名
        name = _certified_real_name(membership, seat.user.phone)
    nickname = None
    if seat.user is not None:
        nickname = seat.user.nickname or seat.user.identity_label
    phone = None
    if seat.user_id and seat.user.phone:
        phone = seat.user.phone
    elif owner is not None:
        if owner_phone is None and hasattr(owner, "phones"):
            first_phone = owner.phones.first()
            owner_phone = first_phone.phone if first_phone is not None else None
        phone = owner_phone or None
    return {
        "nickname": nickname,
        "name": name,
        # REQ-FUNC-292：管理后台席位表显示完整手机号
        "phone": phone,
        "unit_text": (unit.specific_part if unit is not None else None) or (seat.holder_unit_text or None),
        "unit_type": registry_display.unit_type_label(unit) if unit is not None else None,
        "building": unit.building if unit is not None else None,
        "unit_no": unit.unit_no if unit is not None else None,
        "floor": unit.floor if unit is not None else None,
        # REQ-FUNC-287：席位表拆列展示房号与面积
        "room": unit.room if unit is not None else None,
        "area": registry_display.area_text(unit) if unit is not None else None,
    }


class SeatSerializer:
    def __init__(self, rows, many=False, context=None):
        rows = list(rows) if many else [rows]
        details = _holder_details(rows)
        self.data = [seat_view(r, details.get(r.id)) for r in rows]


def _search(field, term):
    if field == "nickname":
        return Q(user__nickname__icontains=term) | Q(user__account_no__icontains=term)
    if field == "phone":
        phone = re.sub(r"\D", "", term)
        if not phone:
            return Q()
        phones = RegistryPhone.objects.filter(owner_id=OuterRef("holder_owner_id"), phone__icontains=phone)
        return Q(user__phone__icontains=phone) | Q(Exists(phones))
    memberships = Membership.objects.filter(user_id=OuterRef("user_id"), ended_at__isnull=True)
    if field == "name":
        certified = memberships.filter(role__in=("HEAD", "OWNER")).filter(
            Q(registry_owner__name__icontains=term)
            | Q(unit__owners__name__icontains=term, unit__owners__phones__phone=OuterRef("user__phone"))
        )
        return Q(holder_owner__name__icontains=term) | Q(holder_name__icontains=term) | Q(Exists(certified))
    units = memberships.filter(Q(unit__specific_part__icontains=term) | Q(unit__room__icontains=term))
    return (Q(holder_owner__unit__specific_part__icontains=term) | Q(holder_owner__unit__room__icontains=term)
            | Q(holder_unit_text__icontains=term) | Q(Exists(units)))


class AdminSeatListCreateView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        if self.preview:
            self.http_method_not_allowed(request)
        qs = Seat.objects.select_related("user", "holder_owner__unit").order_by("-id")
        position = request.query_params.get("position")
        status_param = request.query_params.get("status")
        if position:
            qs = qs.filter(position=position)
        if status_param:
            qs = qs.filter(status=status_param)
        # MOD-157 / IFC-372：分桶与楼栋/单元/楼层过滤（ADR-152）
        bucket = request.query_params.get("bucket", "active")
        if bucket not in ("active", "ended"):
            raise ApiError("INVALID_QUERY", "bucket 取值不合法")
        # REQ-FUNC-292：楼栋/单元/楼层/房号四个过滤控件
        for param, field in (("building", "building"), ("unit_no", "unit_no"),
                             ("floor", "floor"), ("room", "room")):
            value = request.query_params.get(param)
            if not value:
                continue
            lookup = "icontains" if field == "room" else "exact"
            member_units = Membership.objects.filter(
                user_id=OuterRef("user_id"), ended_at__isnull=True,
                **{f"unit__{field}__{lookup}": value},
            ).values("user_id")
            qs = qs.filter(
                Q(**{f"holder_owner__unit__{field}__{lookup}": value}) | Q(Exists(member_units))
            )
        for field in ("nickname", "name", "phone", "unit_keyword"):
            term = request.query_params.get(field, "").strip()
            if term:
                qs = qs.filter(_search(field, term))
        term = request.query_params.get("q", "").strip()
        if term:
            search = _search("nickname", term) | _search("name", term) | _search("unit_keyword", term)
            if re.fullmatch(r"[0-9 +()-]+", term) and re.search(r"[0-9]", term):
                search |= _search("phone", term)
            qs = qs.filter(search)

        today = timezone.localdate()
        binding = {
            "BOUND": Q(user__isnull=False),
            "PENDING_BIND": Q(user__isnull=True, bind_conflict_at__isnull=True),
            "CONFLICT": Q(user__isnull=True, bind_conflict_at__isnull=False),
        }
        terms = {
            "effective": effective_q(today),
            "future": Q(term_start__gt=today),
            "expiring": effective_q(today) & Q(term_end__lte=today + timedelta(days=30)),
        }
        # 先应用通用条件，再统计各标签。历史记录不受当前任期和绑定筛选影响。
        history = qs.filter(status__in=ENDED_STATUSES)
        current = qs.filter(status="ACTIVE")
        for param, choices in (("binding", binding), ("term", terms)):
            value = request.query_params.get(param)
            if value:
                if value not in choices:
                    raise ApiError("INVALID_QUERY", "无效的绑定或任期状态")
                current = current.filter(choices[value])
        scopes = {
            "active": Q(status="ACTIVE"), "pending": binding["PENDING_BIND"], "conflict": binding["CONFLICT"],
            "future": terms["future"], "expiring": terms["expiring"],
            "voting": effective_q(today) & Q(position__in=["CHAIR", "VICE_CHAIR", "MEMBER"], user__isnull=True),
        }
        scope = request.query_params.get("scope", "active")
        if scope not in scopes:
            raise ApiError("INVALID_QUERY", "无效的席位范围")
        counts = current.aggregate(**{key: Count("pk", filter=condition) for key, condition in scopes.items()})
        counts["ended"] = history.count()
        result = history if bucket == "ended" else current.filter(scopes[scope])
        response = page_response(result, request, SeatSerializer)
        response.data.update(ended_count=counts["ended"], counts=counts, today=today)
        return response

    preview = False

    @transaction.atomic
    def post(self, request):
        data = request.data or {}
        position = _position(data)
        if self.preview and "seat_id" in data:
            seat_id = data["seat_id"]
            if type(seat_id) is not int or not 0 < seat_id < 2 ** 63:
                raise ApiError("INVALID_VALUE", "席位编号无效")
            return Response(CommitteeCommands.plan_change(_active_seat(seat_id, lock=False), position))
        if not self.preview:
            _lock_config()
        has_user, has_owner = data.get("user_id") is not None, data.get("registry_owner_id") is not None
        if has_user == has_owner:  # IFC-348：恰好给一个
            raise ApiError("INVALID_VALUE", "user_id 与 registry_owner_id 须恰好给一个")
        user_id = None
        registry_owner_id = None
        if has_owner:
            raw = data.get("registry_owner_id")
            if type(raw) is not int or not 0 < raw < 2 ** 63:
                raise ApiError("INVALID_VALUE", "registry_owner_id 不合法")
            registry_owner_id = raw
        else:
            try:
                user_id = int(data.get("user_id"))
            except (TypeError, ValueError) as exc:
                raise ApiError("INVALID_VALUE", "user_id 不合法") from exc
            from apps.accounts.models import User

            if not 0 < user_id < 2 ** 63 or not User.objects.filter(id=user_id).exists():
                raise ApiError("NOT_FOUND", "用户不存在", 404)
            if not MembershipService.is_owner_of_any(user_id):
                raise ApiError("NOT_AN_OWNER", "目标须是有效产权业主", 422)
        try:
            term_start = parse_date(str(data.get("term_start"))) if data.get("term_start") else timezone.localdate()
        except ValueError:  # DEF-024：格式合法但日期不存在（如 2026-02-30）
            term_start = None
        if term_start is None:
            raise ApiError("INVALID_VALUE", "term_start 格式不正确")
        # IFC-312：不再限制开始日早于今天；上界防止 add_months 对极大日期抛 ValueError [ASSUMPTION] OQ-04
        if term_start > timezone.localdate() + timedelta(days=TERM_START_MAX_DAYS):
            raise ApiError("INVALID_VALUE", "任期开始日过远")
        if self.preview:
            plan = CommitteeCommands.plan_grant(user_id=user_id, registry_owner_id=registry_owner_id,
                                                position=position, term_start=term_start)
            return Response(plan)
        seat = CommitteeCommands.grant(user_id=user_id, registry_owner_id=registry_owner_id,
                                       position=position, term_start=term_start, admin_id=request.user.id,
                                       expected=data.get("expected"))
        return Response(seat_view(seat), status=status.HTTP_201_CREATED)


def _position(data):
    position = data.get("position")
    if not isinstance(position, str) or position not in CAP_FIELDS:
        raise ApiError("INVALID_VALUE", "请选择有效职位")
    return position


def _lock_config():
    # 所有管理员登记和变更按同一配置行串行核验名额，包括首次初始化配置的情况。
    CommitteeConfig.load()
    CommitteeConfig.objects.select_for_update().get(pk=1)


def _active_seat(seat_id, *, lock=True):
    if not 0 < seat_id < 2 ** 63:
        raise ApiError("NOT_FOUND", "平台角色记录不存在", 404)
    qs = Seat.objects.select_for_update() if lock else Seat.objects
    seat = qs.filter(id=seat_id).first()
    if seat is None:
        raise ApiError("NOT_FOUND", "平台角色记录不存在", 404)
    if seat.status != "ACTIVE":
        raise ApiError("ALREADY_ENDED", "平台角色已失效", 409)
    return seat


class AdminSeatDetailView(APIView):
    permission_classes = [IsAdmin]

    @transaction.atomic
    def patch(self, request, seat_id: int):
        _lock_config()
        seat = _active_seat(seat_id)
        data = request.data or {}
        position = _position(data)
        seat = CommitteeCommands.change(seat, position=position, admin_id=request.user.id,
                                        expected=data.get("expected"))
        return Response(seat_view(seat))

    @transaction.atomic
    def delete(self, request, seat_id: int):
        seat = _active_seat(seat_id)
        CommitteeCommands.check_plan((request.data or {}).get("expected"),
                                     {"position": seat.position, "bound_id": seat.user_id})
        CommitteeCommands.revoke(seat, admin_id=request.user.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _owner_candidate_rows(owners) -> list[dict]:
    """清册业主候选行（含席位/注册标注）；调用方须 select_related("unit") 并 prefetch_related("phones")。"""
    owners = list(owners)
    owner_ids = [o.id for o in owners]
    seated_owner_ids = set(Seat.objects.filter(holder_owner_id__in=owner_ids, status="ACTIVE")
                           .values_list("holder_owner_id", flat=True))
    certified = {o.id: SeatBinding.certified_user_of(o) for o in owners}
    certified_user_ids = [uid for uid in certified.values() if uid is not None]
    seated_user_ids = set(Seat.objects.filter(user_id__in=certified_user_ids, status="ACTIVE")
                          .values_list("user_id", flat=True))
    rows = []
    for owner in owners:
        phones = [p.phone for p in owner.phones.all()]
        user_id = certified[owner.id]
        rows.append({
            "owner_id": owner.id, "name": owner.name,
            "phone": phones[0] if phones else None,
            "unit_id": owner.unit_id, "unit_text": owner.unit.specific_part,
            "seated": owner.id in seated_owner_ids or (user_id is not None and user_id in seated_user_ids),
            "registered": user_id is not None,
        })
    return rows


class AdminOwnerCandidatesView(APIView):
    """IFC-350：某专有部分的清册业主候选（姓名 + 手机号），仅管理员。"""
    permission_classes = [IsAdmin]

    def get(self, request):
        raw = request.query_params.get("unit_id")
        try:
            unit_id = int(raw)
        except (TypeError, ValueError) as exc:
            raise ApiError("INVALID_QUERY", "unit_id 不合法") from exc
        if unit_id <= 0:
            raise ApiError("INVALID_QUERY", "unit_id 不合法")
        from apps.registry.models import RegistryUnit

        unit = RegistryUnit.objects.prefetch_related("owners__phones").filter(id=unit_id).first()
        if unit is None:
            raise ApiError("NOT_FOUND", "专有部分不存在", 404)
        owners = [o for o in unit.owners.all() if (o.name or "").strip()]
        return Response({"unit_id": unit.id, "specific_part": unit.specific_part,
                         "owners": _owner_candidate_rows(owners)})


class AdminOwnerSearchView(APIView):
    """按姓名或手机号搜索清册业主（管理员），用于快速选择席位持有人。"""
    permission_classes = [IsAdmin]

    def get(self, request):
        keyword = str(request.query_params.get("keyword") or "").strip()
        if len(keyword) < 2:
            raise ApiError("INVALID_QUERY", "请输入至少 2 个字符的姓名或手机号")
        owners = (RegistryOwner.objects
                  .filter(Q(name__icontains=keyword) | Q(phones__phone__contains=keyword))
                  .select_related("unit").prefetch_related("phones")
                  .distinct().order_by("id")[:20])
        return Response({"keyword": keyword, "owners": _owner_candidate_rows(owners)})


class AdminCommitteeConfigView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(config_view(CommitteeConfig.load()))

    def put(self, request):
        config = CommitteeConfig.load()
        data = request.data or {}
        limits = {
            "cap_chair": (0, 50), "cap_vice": (0, 50), "cap_member": (0, 50), "cap_rep": (0, 500),
            "term_months_chair": (1, 120), "term_months_vice": (1, 120),
            "term_months_member": (1, 120), "term_months_rep": (1, 120),
        }
        for field, (low, high) in limits.items():
            if field in data and data[field] is not None:
                value = data[field]
                if not isinstance(value, int) or isinstance(value, bool) or not (low <= value <= high):
                    from apps.core.audit import AuditActor, AuditService

                    # DEF-017：AC-040-08/AC-064-06 保存失败也写"结果为失败"的审计
                    AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                                        action="COMMITTEE_CONFIG_CHANGED", object_type="committee_config",
                                        object_id="1", result="FAILURE", detail={"field": field})
                    raise ApiError("INVALID_VALUE", f"{field} 取值须在 {low}~{high}")
                setattr(config, field, value)
        config.updated_by_admin_id = request.user.id
        config.save(update_fields=[field for field in limits if data.get(field) is not None]
                                  + ["updated_by_admin_id", "updated_at"])
        from apps.core.audit import AuditActor, AuditService

        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="COMMITTEE_CONFIG_CHANGED", object_type="committee_config",
                            object_id="1", result="SUCCESS", detail={"fields": list(data)})
        return Response(config_view(config))


def config_view(config: CommitteeConfig) -> dict:
    result = {field: getattr(config, field) for field in
              ["cap_chair", "cap_vice", "cap_member", "cap_rep", "term_months_chair",
               "term_months_vice", "term_months_member", "term_months_rep"]}
    over_cap = []
    occupied = dict(Seat.objects.filter(status="ACTIVE").order_by().values_list("position").annotate(n=Count("pk")))
    result["occupied"] = {key: occupied.get(key, 0) for key in CAP_FIELDS}
    for position, field in CAP_FIELDS.items():
        cap = getattr(config, field)
        current = occupied.get(position, 0)
        if cap is not None and current > cap:
            over_cap.append({"position": position, "current": current, "cap": cap})
    result["over_cap"] = over_cap
    # IFC-356：半数同意通过性提示（仅提示、不拦截，Q-B18-33=A）
    from apps.core.config import SystemConfig

    mode = SystemConfig.get("vote.denominator_mode")
    denominator = CommitteeQuery.denominator_for_half_majority(mode)
    pending_bind = CommitteeQuery.pending_bind_count()
    need_agree = denominator // 2 + 1
    result["half_majority_hint"] = {
        "mode": mode, "denominator": denominator, "pending_bind": pending_bind,
        "need_agree": need_agree, "can_pass": (denominator - pending_bind) >= need_agree,
    }
    return result


_ = NotFound
