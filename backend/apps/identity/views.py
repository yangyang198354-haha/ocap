"""身份视图（IFC-030~034）。"""
from django.db.models import Case, Count, Max, Q, Value, When
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.services import AccountService
from apps.core.errors import ApiError
from apps.core.masking import PHONE_RE
from apps.core.permissions import IsAdmin, IsMember
from apps.core.serializers import page_response
from apps.residency.models import Membership
from apps.residency.phone_match import PhoneMatchService

from .services import IdentityService


def _merge_response(kind: str, result: dict) -> dict:
    """合并成功后旧会话已失效：为主账号签发同类型的新令牌（IFC-071/072，AC-012-01）。"""
    primary = result.pop("primary")
    result.pop("report", None)
    if result["merged"]:
        result["token"] = AccountService.issue_token(primary, session_kind=kind)
        result["user"] = {"id": primary.id, "maple_id": primary.maple_id,
                          "nickname": primary.nickname, "avatar_url": primary.avatar_url,
                          "status": primary.status}
    return result


class MeView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        me = IdentityService.me(request.user)
        if request.query_params.get("sync") == "1":
            from .sync import snapshot
            return Response(snapshot(request.user, me, request.query_params.get("known")))
        return Response(me)


class UserProfileView(APIView):
    """MOD-154 / IFC-370：登录用户查看他人 profile（字段白名单，ADR-147）。"""

    permission_classes = [IsMember]

    def get(self, request, user_id: int):
        return Response(IdentityService.public_profile(user_id, viewer=request.user))


class PhoneBindView(APIView):
    permission_classes = [IsMember]
    guided = False

    def post(self, request):
        data = request.data or {}
        kind = AccountService.session_kind_of(request.auth)  # 合并后旧令牌会被删除，先取类型
        result = IdentityService.bind_phone(
            request.user, str(data.get("phone", "")), str(data.get("code", "")),
            allow_merge=not self.guided or data.get("confirm_merge") is True,
        )
        if result.get("requires_merge_confirmation"):
            return Response(result)
        response = _merge_response(kind, result)
        # ADR-130：auto_bound 已弃用、恒为空（保留仅为兼容）；首次绑定（非合并）开启待确认状态，合并则不触发并使其失效
        response["auto_bound"] = []
        if response["merged"]:
            PhoneMatchService.expire(request.user)
            response["registry_match"] = {"pending": False, "count": 0}
        else:
            count = PhoneMatchService.open_prompt(request.user)
            response["registry_match"] = {"pending": count > 0, "count": count}
        return Response(response)


class PhoneChangeView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        data = request.data or {}
        kind = AccountService.session_kind_of(request.auth)
        result = IdentityService.change_phone(
            request.user, str(data.get("old_phone", "")), str(data.get("new_phone", "")),
            str(data.get("old_code", "")), str(data.get("new_code", "")),
        )
        PhoneMatchService.expire(request.user)  # 更换手机号不触发匹配，原待确认状态失效（AC-239-05）
        return Response(_merge_response(kind, result))


class CancelAccountView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        data = request.data or {}
        phone = str(data.get("phone", ""))
        if not PHONE_RE.match(phone):
            raise ApiError("INVALID_TARGET", "手机号格式不正确")
        IdentityService.cancel(request.user, phone, str(data.get("code", "")))
        return Response(status=status.HTTP_204_NO_CONTENT)


class MembershipSerializer:
    def __init__(self, rows, many=False, context=None):
        from apps.accounts.directory import real_names
        from apps.registry import display as registry_display

        rows = rows if many else [rows]
        # IFC-246：实名取手机号与该专有部分清册业主手机号匹配的结果，按用户批量计算
        memberships_by_user = {}
        user_ids = {m.user_id for m in rows}
        if user_ids:
            active = (Membership.objects.filter(user_id__in=user_ids, ended_at__isnull=True)
                      .select_related("unit").prefetch_related("unit__owners__phones"))
            for m in active:
                memberships_by_user.setdefault(m.user_id, []).append(m)
        real_name_by_user = {}
        for m in rows:
            if m.user_id in real_name_by_user:
                continue
            names = real_names(user=m.user, memberships=memberships_by_user.get(m.user_id, []))
            real_name_by_user[m.user_id] = "、".join(names) or None
        self.data = [{
            "id": m.id, "unit_id": m.unit_id, "specific_part": m.unit.specific_part,
            # REQ-FUNC-284：房屋关系表拆列展示楼栋/单元/楼层/房号/类型/面积
            "building": m.unit.building, "unit_no": m.unit.unit_no or None,
            "floor": m.unit.floor or None, "room": m.unit.room,
            "unit_type": registry_display.unit_type_label(m.unit),
            "area": registry_display.area_text(m.unit),
            "role": m.role, "source": m.source, "certified_at": m.certified_at,
            "same_unit_match": getattr(m, "same_unit_match", False),
            # REQ-FUNC-292：管理后台显示实名与完整手机号
            "real_name": real_name_by_user.get(m.user_id)
            or (m.registry_owner.name if m.registry_owner_id else None),
            "user": {"id": m.user_id, "account_no": m.user.identity_label,
                     "nickname": m.user.nickname,
                     "phone": m.user.phone or None},
        } for m in rows]


def _owner_unit_ids(term: str):
    """AC-269-01：按清册业主姓名反查专有部分，使该业主名下的同住人也进入结果。"""
    return Membership.objects.filter(
        ended_at__isnull=True, role__in=("HEAD", "OWNER"),
        registry_owner__name__icontains=term,
    ).values("unit_id")


def _user_ids_by_real_name(term: str):
    """IFC-246：实名搜索按用户维度匹配（手机号与清册业主姓名需同源）。"""
    from apps.accounts.directory import real_name_q
    from apps.accounts.models import User

    return User.objects.filter(real_name_q(term)).values("id")


class MembershipGroupSerializer:
    """先对命中的房屋分页，再批量取本页的匹配成员和未过滤的全户人数。"""

    def __init__(self, rows, many, context):
        groups = {row["unit_id"]: {"unit_id": row["unit_id"], "members": []} for row in rows}
        matches = context["matches"].filter(unit_id__in=groups).order_by("role", "certified_at", "id")
        for member in MembershipSerializer(matches, many=True).data:
            groups[member["unit_id"]]["members"].append(member)
        totals = (Membership.objects.filter(unit_id__in=groups, ended_at__isnull=True)
                  .values("unit_id").annotate(total=Count("id")))
        for row in totals:
            groups[row["unit_id"]]["total"] = row["total"]
        self.data = [group for group in groups.values() if group["members"]]


def _positive_id(value):
    try:
        number = int(value)
        if 0 < number < 2 ** 63:
            return number
    except (ValueError, TypeError):
        pass
    raise ApiError("INVALID_QUERY", "无效的记录编号")


class AdminMembershipListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        qs = (Membership.objects.filter(ended_at__isnull=True)
              .select_related("unit", "user", "registry_owner").order_by("-id"))
        role = request.query_params.get("role")
        for key in ("user_id", "unit_id"):
            if key in request.query_params:
                qs = qs.filter(**{key: _positive_id(request.query_params[key])})
        # MOD-159 / IFC-374：楼栋/单元/楼层过滤与姓名/电话搜索（ADR-153）
        building = request.query_params.get("building")
        unit_no = request.query_params.get("unit_no")
        floor = request.query_params.get("floor")
        if building:
            qs = qs.filter(unit__building=building)
        if unit_no:
            qs = qs.filter(unit__unit_no=unit_no)
        if floor:
            qs = qs.filter(unit__floor=floor)
        # REQ-FUNC-292：房号作为独立过滤控件
        room = request.query_params.get("room", "")[:32]
        if room:
            qs = qs.filter(unit__room__icontains=room)
        # REQ-FUNC-284：独立的"专有部分标识 / 户号"过滤，同时包含匹配两者（D-04）
        unit_keyword = request.query_params.get("unit_keyword", "")[:64]
        if unit_keyword:
            qs = qs.filter(Q(unit__specific_part__icontains=unit_keyword)
                           | Q(unit__room__icontains=unit_keyword))
        phone = request.query_params.get("phone", "").strip()
        if phone:
            if not phone.isdigit() or not 4 <= len(phone) <= 11:
                raise ApiError("INVALID_QUERY", "phone 须为 4~11 位数字")
            if len(phone) == 4:
                qs = qs.filter(user__phone__endswith=phone)
            else:
                qs = qs.filter(user__phone__icontains=phone)
        direct = Q()
        for field in ("q", "name"):
            term = request.query_params.get(field, "")[:32]
            if not term:
                continue
            person = Q(registry_owner__name__icontains=term) | Q(user_id__in=_user_ids_by_real_name(term))
            if field == "q":
                person |= Q(user__account_no__icontains=term) | Q(user__nickname__icontains=term)
            direct &= person
            qs = qs.filter(person | Q(unit_id__in=_owner_unit_ids(term)))

        # 身份标签统计保留其他筛选条件，去重人数和房屋数则包含身份筛选。
        counts = dict(qs.order_by().values_list("role").annotate(total=Count("id")))
        if role:
            qs = qs.filter(role=role)
        totals = qs.aggregate(users=Count("user_id", distinct=True), units=Count("unit_id", distinct=True))
        if direct:
            qs = qs.annotate(same_unit_match=Case(When(direct, then=Value(False)), default=Value(True)))
        if request.query_params.get("group_by") == "unit":
            units = qs.values("unit_id").annotate(latest=Max("id")).order_by("-latest")
            response = page_response(units, request, MembershipGroupSerializer, matches=qs)
        else:
            if "unit_id" in request.query_params:
                qs = qs.order_by("role", "certified_at", "id")
            response = page_response(qs, request, MembershipSerializer)
        response.data["role_counts"] = {key: counts.get(key, 0) for key, _ in Membership.ROLES}
        response.data["role_counts"]["all"] = sum(counts.values())
        response.data["totals"] = {**totals, "relations": counts.get(role, 0) if role else sum(counts.values())}
        return response


class AdminMembershipRevokeView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        membership_id = _positive_id(request.query_params.get("membership_id"))
        row = Membership.objects.filter(pk=membership_id, ended_at__isnull=True).first()
        if not row:
            raise ApiError("MEMBERSHIP_CHANGED", "该关系已变更，请刷新后核对", 409)
        return Response(IdentityService.revoke_preview(row))

    def post(self, request):
        data = request.data or {}
        try:
            user_id = int(data.get("user_id"))
            unit_id = int(data.get("unit_id"))
        except (TypeError, ValueError) as exc:
            raise ApiError("INVALID_VALUE", "user_id 与 unit_id 必填") from exc
        return Response(IdentityService.revoke_membership(
            user_id, unit_id, request.user.id, expected=data.get("expected")))
