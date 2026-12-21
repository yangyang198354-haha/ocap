"""分类只允许增补、停用和排序。单据保存名称快照，不重写历史分类。"""
import json

from django.db import IntegrityError, transaction
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import AuditActor, AuditService
from apps.core.errors import ApiError
from apps.core.permissions import IsAdmin, IsMember

from .models import LedgerCategory, LedgerEntry


def enabled_names(direction):
    return set(LedgerCategory.objects.filter(direction=direction, enabled=True).values_list("name", flat=True))


def expense_name(value):
    if not isinstance(value, str) or value.strip() not in enabled_names("EXPENSE"):
        raise ApiError("INVALID_VALUE", "请选择启用的支出类型")
    return value.strip()


def import_mapping(request, direction):
    try:
        mapping = json.loads(request.data.get("category_map", "{}"))
    except (TypeError, ValueError):
        raise ApiError("INVALID_VALUE", "类型映射格式错误") from None
    names = enabled_names(direction)
    if not isinstance(mapping, dict) or any(
            not isinstance(v, str) or v not in names or k in names for k, v in mapping.items()
    ):
        raise ApiError("INVALID_VALUE", "请选择启用的收支类型")
    return mapping


def _rows(qs):
    return list(qs.values("id", "name", "direction", "enabled", "position"))


class CategoryListView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        return Response(_rows(LedgerCategory.objects.filter(enabled=True)))


class AdminCategoryView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(_rows(LedgerCategory.objects.all()))

    @transaction.atomic
    def post(self, request):
        direction = request.data.get("direction")
        name = request.data.get("name")
        if not isinstance(direction, str) or direction not in dict(LedgerEntry.DIRECTIONS) or not isinstance(name, str):
            raise ApiError("INVALID_VALUE", "请选择方向并填写名称")
        name = name.strip()
        if not 1 <= len(name) <= 32 or name in ("ADVANCE", "SETTLEMENT", "REIMBURSEMENT", "INCOME"):
            raise ApiError("INVALID_VALUE", "名称须为 1 至 32 字且不能使用系统代码")
        group = list(LedgerCategory.objects.select_for_update().filter(direction=direction))
        try:
            row = LedgerCategory.objects.create(direction=direction, name=name, position=len(group))
        except IntegrityError:
            raise ApiError("INVALID_VALUE", "该方向已有同名类型，请检查停用项") from None
        return self._result(request, row, "CREATE")

    @transaction.atomic
    def patch(self, request, category_id=None):
        rows = list(LedgerCategory.objects.select_for_update())
        row = next((r for r in rows if r.pk == category_id), None)
        if not row:
            raise ApiError("NOT_FOUND", "类型不存在", 404)
        group = [r for r in rows if r.direction == row.direction]
        if isinstance(request.data.get("enabled"), bool):
            row.enabled = request.data["enabled"]
            if not any(r.enabled for r in group):
                raise ApiError("INVALID_VALUE", "每个方向至少保留一个启用类型")
            row.save(update_fields=["enabled"])
            return self._result(request, row, "ENABLE" if row.enabled else "DISABLE")
        move = request.data.get("move")
        if move not in ("up", "down"):
            raise ApiError("INVALID_VALUE", "请选择启停或调整顺序")
        other = group.index(row) + (-1 if move == "up" else 1)
        if 0 <= other < len(group):
            target = group[other]
            row.position, target.position = target.position, row.position
            LedgerCategory.objects.bulk_update([row, target], ["position"])
        return self._result(request, row, move.upper())

    def _result(self, request, row, operation):
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="LEDGER_CATEGORY_" + operation, object_type="ledger_category",
                            object_id=str(row.pk), result="SUCCESS",
                            detail={"name": row.name, "direction": row.direction, "position": row.position})
        return Response(_rows(LedgerCategory.objects.all()))
