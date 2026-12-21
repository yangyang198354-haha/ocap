"""收入视图（IFC-100~105）。"""
import csv
import io
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.approval.models import ApprovalFlow
from apps.approval.services import ApprovalEngine
from apps.core.attachments import AttachmentService, count_limit, linked_attachment_list
from apps.core.audit import AuditActor, AuditService
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.core.limits import INCOME_IMPORT_MAX_ROWS, INCOME_MANUAL_MAX_RECORDS
from apps.core.money import money
from apps.core.permissions import IsIncomeMember, IsMember
from apps.core.serializers import page_response
from apps.ledger.categories import enabled_names, import_mapping
from apps.ledger.services import AccountService

from .models import IncomeRecord, IncomeSheet
from .services import is_original_approver_of, recalculate, soft_delete_sheet, void_sheet

COLUMNS = ["日期", "金额", "收入类别", "来源说明", "备注"]


def _parse_date(raw) -> object:
    if hasattr(raw, "year"):
        return raw
    text = str(raw).strip().replace("/", "-")
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError("日期格式不正确")


def _parse_amount(raw, limit: Decimal | None = None) -> Decimal:
    if limit is None:
        limit = SystemConfig.amount_max()
    try:
        amount = Decimal(str(raw).replace(",", "").strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("金额格式不正确") from exc
    if amount <= 0 or amount > limit or amount.as_tuple().exponent < -2:
        raise ValueError(f"金额须为正数、最多两位小数且不超过 {limit:.2f}")
    return amount


_FIELD_ALIASES = {"occurred_on": "日期", "amount": "金额", "category": "收入类别",
                  "source_note": "来源说明", "remark": "备注"}


def _record_row(values: dict, line_no: int = 1, *, limit: Decimal | None = None) -> dict:
    if not isinstance(values, dict):
        raise ValueError("记录格式不正确")
    # 接口 JSON 使用英文字段名（IFC-110），导入文件使用中文列名；统一成中文列名处理
    values = {**{_FIELD_ALIASES.get(k, k): v for k, v in values.items()}}
    if "日期" not in values or "金额" not in values:
        raise ValueError("缺少日期或金额")
    occurred_on = _parse_date(values["日期"])
    category = str(values.get("收入类别", "") or "").strip()
    if len(category) > 32:
        raise ValueError("收入类别超长")
    source_note = str(values.get("来源说明", "") or "").strip()
    if len(source_note) > 200:
        raise ValueError("来源说明超长")
    remark = str(values.get("备注", "") or "").strip()
    if len(remark) > 200:
        raise ValueError("备注超长")
    return {"line_no": line_no, "occurred_on": occurred_on, "amount": _parse_amount(values["金额"], limit),
            "category": category, "source_note": source_note, "remark": remark}


def _parse_rows(rows: list[list], *, allowed=None, mapping=None, limit: Decimal | None = None) -> dict:
    if limit is None:
        limit = SystemConfig.amount_max()
    if len(rows) > INCOME_IMPORT_MAX_ROWS + 1:
        raise ApiError("IMPORT_FILE_INVALID", "文件行数超过 5000")
    if not rows:
        raise ApiError("IMPORT_COLUMNS_MISSING", "缺少列", 400, {"columns": COLUMNS})
    header = [str(c).strip() if c is not None else "" for c in rows[0]]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise ApiError("IMPORT_COLUMNS_MISSING", "缺少列", 400, {"columns": missing})
    index = {c: header.index(c) for c in COLUMNS}
    valid, errors, valid_rows = [], [], []
    seen: set = set()
    total = 0
    for row_no, row in enumerate(rows[1:], start=2):
        if not any(str(c).strip() for c in row if c is not None):
            continue
        total += 1
        values = {c: (row[index[c]] if index[c] < len(row) else "") for c in COLUMNS}
        try:
            parsed = _record_row(values, line_no=len(valid) + 1, limit=limit)
        except ValueError as exc:
            # REQ-FUNC-059 / AC-059-03：错误行跳过并提示，其余有效行照常导入
            errors.append({"row": row_no, "reason": "INVALID_FIELD", "detail": str(exc)})
            continue
        name = parsed["category"]
        parsed["category"] = (mapping or {}).get(name, name)
        if allowed is not None and parsed["category"] not in allowed:
            errors.append({"row": row_no, "reason": "CATEGORY", "category": name, "detail": "收入类型未匹配"})
            continue
        key = duplicate_key(parsed)
        if key in seen:  # AC-059-02：文件内四项全同的重复行跳过
            errors.append({"row": row_no, "reason": "DUPLICATE", "detail": "与文件内另一行重复"})
            continue
        seen.add(key)
        valid.append(parsed)
        valid_rows.append(row_no)
    if total == 0:
        raise ApiError("IMPORT_FILE_INVALID", "文件没有数据行")
    return {"records": valid, "errors": errors, "total": total, "row_numbers": valid_rows}


def duplicate_key(record: dict) -> tuple:
    """重复判定：日期、金额、类别、来源说明四项全同（OQ-12）。"""
    return (record["occurred_on"], record["amount"], record["category"], record["source_note"])


def _existing_duplicate_keys(account) -> set:
    """同一账户（含历史未归属账户的旧表）下已有 PENDING/EFFECTIVE 记录的四项键。

    多账户后重复判定按账户隔离，避免不同账户同日同额同类同说明的合法收入被误跳过。
    """
    rows = (IncomeRecord.objects.filter(sheet__status__in=["PENDING", "EFFECTIVE"])
            .filter(Q(sheet__account=account) | Q(sheet__account__isnull=True))
            .values_list("occurred_on", "amount", "category", "source_note"))
    return set(rows)


class IncomeTemplateView(APIView):
    """收入表批量导入模板（xlsx / csv），仅业委会成员可下载。"""
    permission_classes = [IsIncomeMember]

    def get(self, request):
        file_type = str(request.query_params.get("file_type") or "xlsx").lower()
        if file_type not in {"xlsx", "csv"}:
            raise ApiError("INVALID_VALUE", "file_type 仅支持 xlsx 或 csv")
        if file_type == "csv":
            buffer = io.StringIO()
            csv.writer(buffer).writerow(COLUMNS)
            resp = HttpResponse("\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8")
        else:
            from openpyxl import Workbook
            from openpyxl.styles import Font

            wb = Workbook()
            ws = wb.active
            ws.title = "收入表"
            ws.append(COLUMNS)
            for cell in ws[1]:
                cell.font = Font(bold=True)
            for column, width in {"A": 14, "B": 12, "C": 16, "D": 28, "E": 24}.items():
                ws.column_dimensions[column].width = width
            notes = wb.create_sheet("填写说明")
            for line in (
                "列顺序固定：日期、金额、收入类别、来源说明、备注；表头不可改名或删除。",
                "日期格式 YYYY-MM-DD（也兼容 YYYY/MM/DD）；金额大于 0、最多两位小数。",
                "收入类别须匹配启用的收入类型；来源说明和备注各 ≤200 字；日期、金额必填。",
                "支持 xlsx / CSV，文件 ≤5MB、数据行 ≤5000 行。",
                "重复行（日期+金额+收入类别+来源说明全同）会被跳过；错误行跳过并提示行号。",
                "导入后为草稿，需选择审批流程并提交，审批通过后才生效。",
                "示例：2026-11-01 | 100.50 | 停车费 | 10月停车收入 | （备注可空）",
            ):
                notes.append([line])
            notes.column_dimensions["A"].width = 90
            out = io.BytesIO()
            wb.save(out)
            resp = HttpResponse(
                out.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        resp["Content-Disposition"] = f'attachment; filename="income_import_template.{file_type}"'
        return resp


class IncomeImportView(APIView):
    preview = False
    permission_classes = [IsIncomeMember]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        file = request.FILES.get("file")
        if file is None:
            raise ApiError("FILE_REQUIRED", "缺少文件")
        if file.size > 5 * 1024 * 1024:
            raise ApiError("FILE_TOO_LARGE", "文件超过 5 MB", 413)
        if self.preview and request.data.get("account_id") in (None, ""):
            raise ApiError("INVALID_VALUE", "预检请选择账户")
        name = str(request.data.get("file_name") or file.name or "").lower()
        raw = file.read()
        try:
            rows = _read_csv(raw) if name.endswith(".csv") else _read_xlsx(raw)
        except ImportError as exc:
            raise ApiError("IMPORT_UNAVAILABLE", "服务端缺少 xlsx 解析依赖", 503) from exc
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError("IMPORT_FILE_INVALID", "文件无法解析") from exc
        mapping = import_mapping(request, "INCOME")
        parsed = _parse_rows(rows, allowed=enabled_names("INCOME"), mapping=mapping, limit=SystemConfig.amount_max())
        account = AccountService.resolve_account(request.data.get("account_id"))
        # AC-059-02：与同账户已有 PENDING/EFFECTIVE 记录四项全同的行同样跳过
        existing = _existing_duplicate_keys(account)
        kept = []
        for record, row_no in zip(parsed["records"], parsed["row_numbers"]):
            if duplicate_key(record) in existing:
                parsed["errors"].append({"row": row_no, "reason": "DUPLICATE",
                                         "detail": "与已有收入记录重复"})
            else:
                kept.append(record)
        for line_no, record in enumerate(kept, start=1):
            record["line_no"] = line_no
        from apps.core.import_preview import import_preview, verify_preview

        if self.preview:
            return Response(import_preview(raw, account, kept, parsed["errors"], mapping))
        if any(e["reason"] == "CATEGORY" for e in parsed["errors"]):
            raise ApiError("INVALID_VALUE", "存在未匹配的收入类型，请先预检并选择对应类型")
        if request.data.get("preview_id"):
            verify_preview(request.data["preview_id"], raw, account, parsed["errors"], mapping)
        parsed["records"] = kept
        skipped = parsed["errors"][:100]
        if not kept:  # AC-059-05：全部行重复或错误，不创建收入表
            return Response({"sheet": None, "import_summary": {
                "total_rows": parsed["total"], "imported": 0,
                "failed": len(parsed["errors"]), "errors": skipped}})
        title = request.data.get("title") or None
        origin = _origin_of(request.data, request.user)
        from apps.committee.services import CommitteeQuery

        with transaction.atomic():
            sheet = IncomeSheet.objects.create(title=title, source="IMPORT", account=account,
                                               creator_labels=",".join(
                                                   CommitteeQuery.identity_labels(request.user.id)),
                                               submitted_by=request.user, origin=origin)
            IncomeRecord.objects.bulk_create([IncomeRecord(sheet=sheet, **row)
                                              for row in parsed["records"]])
            recalculate(sheet)
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.identity_label),
                            action="INCOME_IMPORTED", object_type="income_sheet",
                            object_id=str(sheet.id), result="SUCCESS",
                            detail={"rows": parsed["total"], "failed": len(parsed["errors"]),
                                    "origin_id": origin.id if origin else None})
        return Response({**sheet_view(sheet), "import_summary": {
            "total_rows": parsed["total"], "imported": len(parsed["records"]),
            "failed": len(parsed["errors"]), "errors": parsed["errors"][:100],
        }}, status=status.HTTP_201_CREATED)


def _read_csv(raw: bytes) -> list[list]:
    return [row for row in csv.reader(io.StringIO(raw.decode("utf-8-sig")))]


def _read_xlsx(raw: bytes) -> list[list]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    rows = []
    for i, row in enumerate(sheet.iter_rows(values_only=True)):
        if i > 5000:
            break
        rows.append(list(row))
    workbook.close()
    return rows


class AdminSheetListView(APIView):
    permission_classes = [IsIncomeMember]

    def get(self, request):
        qs = IncomeSheet.objects.select_related("account").filter(deleted_at__isnull=True).order_by("-created_at")
        if request.query_params.get("account_id"):
            qs = qs.filter(account=AccountService.resolve_account(request.query_params["account_id"]))
        month = request.query_params.get("month")
        if month:
            try:
                period = datetime.strptime(month, "%Y-%m")
            except ValueError:
                raise ApiError("INVALID_QUERY", "月份格式应为 YYYY-MM") from None
            qs = qs.filter(Q(status="EFFECTIVE", effective_at__year=period.year, effective_at__month=period.month)
                           | (~Q(status="EFFECTIVE") & Q(created_at__year=period.year, created_at__month=period.month)))
        summary = None
        if request.query_params.get("summary") == "1":
            summary = qs.aggregate(amount=Sum("total_amount", filter=Q(status="EFFECTIVE")),
                                   pending=Count("pk", filter=Q(status="PENDING")),
                                   drafts=Count("pk", filter=Q(status="DRAFT")))
            summary["amount"] = money(summary["amount"] or Decimal("0.00"))
        for param in ("status",):
            value = request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        # DEF-019：带 can_void，前端据此显示作废按钮（与 void_sheet 的原审批人校验一致）
        response = page_response(qs, request, SheetSerializer, user_id=request.user.id)
        if summary is not None:
            response.data["summary"] = summary
        return response

    def post(self, request):
        """单条/多条逐条录入（REQ-FUNC-048，AC-058-01/-08）：创建只含所录记录的 DRAFT 收入表。"""
        data = request.data or {}
        rows = data.get("records")
        if not isinstance(rows, list) or not (1 <= len(rows) <= INCOME_MANUAL_MAX_RECORDS):
            raise ApiError("INVALID_VALUE", "records 须为 1~500 条")
        limit = SystemConfig.amount_max()
        allowed = enabled_names("INCOME")
        valid, errors = [], []
        for idx, raw in enumerate(rows, start=1):
            try:
                row = _record_row(raw, line_no=idx, limit=limit)
                if row["category"] not in allowed:
                    raise ValueError("请选择启用的收入类型")
                valid.append(row)
            except ValueError as exc:
                errors.append({"row": idx, "reason": "INVALID_FIELD", "detail": str(exc)})
        if errors:  # 逐条录入不跳过错误：整体拒绝，便于当场更正
            raise ApiError("INCOME_RECORD_INVALID", "收入记录存在错误", 400, {"errors": errors[:100]})
        voucher_ids = _voucher_ids(data.get("voucher_ids"))
        origin = _origin_of(data, request.user)
        account = AccountService.resolve_account(data.get("account_id"))
        from apps.committee.services import CommitteeQuery

        with transaction.atomic():
            sheet = IncomeSheet.objects.create(
                title=data.get("title") or None, source="MANUAL", account=account,
                creator_labels=",".join(CommitteeQuery.identity_labels(request.user.id)),
                submitted_by=request.user, origin=origin)
            IncomeRecord.objects.bulk_create([IncomeRecord(sheet=sheet, **row) for row in valid])
            if voucher_ids:
                AttachmentService.link(voucher_ids, linked_type="income_sheet",
                                       linked_id=str(sheet.id), purpose="INCOME_VOUCHER",
                                       owner=request.user)
            recalculate(sheet)
        return Response(sheet_detail_view(sheet), status=status.HTTP_201_CREATED)


def _voucher_ids(values) -> list:
    if not values:
        return []
    if not isinstance(values, list):
        raise ApiError("INVALID_VALUE", "voucher_ids 须为列表")
    if len(values) > int(count_limit("INCOME_VOUCHER")):
        raise ApiError("ATTACHMENT_LIMIT", "凭证附件数量超过上限")
    parsed = []
    for raw in values:
        try:
            parsed.append(uuid.UUID(str(raw)))
        except ValueError as exc:
            raise ApiError("ATTACHMENT_LIMIT", "附件 id 不合法") from exc
    return parsed


class AdminSheetDetailView(APIView):
    permission_classes = [IsIncomeMember]

    def get(self, request, sheet_id: int):
        return Response(sheet_detail_view(_get_sheet(sheet_id)))

    def put(self, request, sheet_id: int):
        """小程序通过 PUT 整表替换收入明细，任一行有误则保留原草稿。"""
        return self._replace_records(request, sheet_id, strict=True)

    def patch(self, request, sheet_id: int):
        return self._replace_records(request, sheet_id, strict=False)

    @transaction.atomic
    def _replace_records(self, request, sheet_id, *, strict):
        sheet = _get_sheet(sheet_id, for_update=True)
        if sheet.status not in {"DRAFT", "WITHDRAWN"}:
            raise ApiError("IMMUTABLE", "该收入表不可编辑", 409)
        data = request.data or {}
        rows = data.get("records")
        if rows is None:
            raise ApiError("INVALID_VALUE", "缺少 records")
        if not isinstance(rows, list):
            raise ApiError("INVALID_VALUE", "records 须为列表")
        limit = SystemConfig.amount_max()
        allowed = enabled_names("INCOME")
        valid, errors = [], []
        for idx, raw in enumerate(rows, start=1):
            try:
                row = _record_row(raw, line_no=len(valid) + 1, limit=limit)
                if row["category"] not in allowed:
                    raise ApiError("INCOME_RECORD_INVALID", f"第 {idx} 行请选择启用的收入类型")
                valid.append(row)
            except ValueError as exc:
                errors.append({"row": idx, "reason": "INVALID_FIELD", "detail": str(exc)})
        if strict and (errors or not valid):
            raise ApiError("INCOME_RECORD_INVALID", "请修正收入明细", 400, {"errors": errors[:100]})
        voucher_ids = _voucher_ids(data.get("voucher_ids"))
        sheet.records.all().delete()
        IncomeRecord.objects.bulk_create([IncomeRecord(sheet=sheet, **row) for row in valid])
        if "title" in data:
            sheet.title = data["title"] or None
        if voucher_ids:
            AttachmentService.link(voucher_ids, linked_type="income_sheet",
                                   linked_id=str(sheet.id), purpose="INCOME_VOUCHER",
                                   owner=request.user)
        recalculate(sheet)
        return Response({**sheet_detail_view(sheet), "errors": errors})


class SheetSubmitView(APIView):
    permission_classes = [IsIncomeMember]

    def post(self, request, sheet_id: int):
        with transaction.atomic():
            sheet = _get_sheet(sheet_id, for_update=True)
            if sheet.status != "DRAFT":
                raise ApiError("NOT_SUBMITTABLE", "仅草稿可提交", 409)
            flow = _flow(request.data or {})
            if not sheet.records.exists():
                raise ApiError("INCOME_SHEET_EMPTY", "收入表没有记录", 409)
            if not set(sheet.records.values_list("category", flat=True)) <= enabled_names("INCOME"):
                raise ApiError("INVALID_VALUE", "收入类型已停用或未匹配，请先修改")
            recalculate(sheet)
            instance = ApprovalEngine.submit(scope="INCOME", subject_type="income_sheet",
                                             subject_id=sheet.id, flow_id=flow.id,
                                             submitter=request.user)
            sheet.status = "PENDING"
            sheet.approval_instance_id = instance.id
            sheet.save(update_fields=["status", "approval_instance_id"])
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.identity_label),
                            action="INCOME_SUBMITTED", object_type="income_sheet",
                            object_id=str(sheet.id), result="SUCCESS",
                            detail={"origin_id": sheet.origin_id})
        return Response(sheet_view(sheet))


class SheetResubmitView(APIView):
    permission_classes = [IsIncomeMember]

    def post(self, request, sheet_id: int):
        with transaction.atomic():
            sheet = _get_sheet(sheet_id, for_update=True)
            if sheet.status != "WITHDRAWN":
                raise ApiError("NOT_RESUBMITTABLE", "该收入表已结束，如需再次提交请新建", 409)
            flow = _flow(request.data or {})
            if not sheet.records.exists():
                raise ApiError("INCOME_SHEET_EMPTY", "收入表没有记录", 409)
            if not set(sheet.records.values_list("category", flat=True)) <= enabled_names("INCOME"):
                raise ApiError("INVALID_VALUE", "收入类型已停用或未匹配，请先修改")
            recalculate(sheet)
            sheet.status = "PENDING"
            sheet.revision += 1
            sheet.decided_at = None
            sheet.save(update_fields=["status", "revision", "decided_at"])
            instance = ApprovalEngine.resubmit(scope="INCOME", subject_type="income_sheet",
                                               subject_id=sheet.id, flow_id=flow.id,
                                               submitter=sheet.submitted_by, revision=sheet.revision)
            sheet.approval_instance_id = instance.id
            sheet.save(update_fields=["approval_instance_id"])
        return Response(sheet_view(sheet))


class SheetWithdrawView(APIView):
    permission_classes = [IsIncomeMember]

    def post(self, request, sheet_id: int):
        sheet = _get_sheet(sheet_id)
        if sheet.status != "PENDING":
            raise ApiError("ALREADY_DECIDED", "该收入表已处理", 409)
        if sheet.submitted_by_id != request.user.id:
            raise ApiError("FORBIDDEN", "仅提交人可撤回", 403)
        instance = ApprovalEngine.pending_instance("income_sheet", sheet.id)
        if instance is None:
            raise ApiError("NOT_FOUND", "审批实例不存在", 404)
        ApprovalEngine.withdraw(instance.id, request.user)
        sheet.refresh_from_db()
        return Response(sheet_view(sheet))


class SheetVoidView(APIView):
    permission_classes = [IsIncomeMember]

    def post(self, request, sheet_id: int):
        sheet = void_sheet(sheet_id, request.user, str(request.data.get("reason") or "").strip()[:200])
        return Response(sheet_view(sheet))


class SheetDeleteView(APIView):
    """软删除草稿/已撤回的收入表（REQ-FUNC-048 补充：录入后不想提交可删除）。"""
    permission_classes = [IsIncomeMember]

    def post(self, request, sheet_id: int):
        soft_delete_sheet(sheet_id, request.user)
        return Response({"id": sheet_id, "deleted": True})


class IncomeSheetListView(APIView):
    # DEF-002：已生效收入表对所有登录用户可见，录入/审批入口仍在 admin 视图。
    permission_classes = [IsMember]

    def get(self, request):
        qs = (IncomeSheet.objects.select_related("account").filter(status="EFFECTIVE", deleted_at__isnull=True)
              .order_by("-period_start", "-id"))
        period_start = request.query_params.get("period_start")
        period_end = request.query_params.get("period_end")
        if period_start:
            qs = qs.filter(period_end__gte=period_start)
        if period_end:
            qs = qs.filter(period_start__lte=period_end)
        return page_response(qs, request, SheetSerializer)


class IncomeSheetDetailView(APIView):
    # DEF-002：已生效收入表明细对所有登录用户可见。
    permission_classes = [IsMember]

    def get(self, request, sheet_id: int):
        sheet = _get_sheet(sheet_id)
        if sheet.status != "EFFECTIVE":
            raise ApiError("FORBIDDEN", "无权查看", 403)
        return Response(sheet_detail_view(sheet))


class SheetSerializer:
    def __init__(self, rows, many=False, context=None):
        rows = rows if many else [rows]
        user_id = (context or {}).get("user_id")
        self.data = [sheet_view(r, with_approval=False) if user_id is None else
                     {**sheet_view(r, with_approval=False),
                      "can_void": r.status == "EFFECTIVE" and is_original_approver_of(r, user_id)}
                     for r in rows]


def sheet_view(sheet: IncomeSheet, *, with_approval: bool = True) -> dict:
    data = {
        "id": sheet.id, "title": sheet.title, "source": sheet.source,
        "period_start": sheet.period_start, "period_end": sheet.period_end,
        "total_amount": money(sheet.total_amount), "status": sheet.status,
        "submitted_by": sheet.submitted_by_id, "created_at": sheet.created_at,
        "decided_at": sheet.decided_at, "effective_at": sheet.effective_at,
        "origin_id": sheet.origin_id,
        "account_id": sheet.account_id,
        "account_name": sheet.account.name if sheet.account_id else None,
        "reopened_by_id": sheet.reissued.order_by("id").values_list("id", flat=True).first(),
    }
    if with_approval:
        data["approval_instance_id"] = ApprovalEngine.instance_id_of("income_sheet", sheet.id)
    return data


def sheet_detail_view(sheet: IncomeSheet) -> dict:
    return {**sheet_view(sheet), "void_reason": sheet.void_reason,
            "attachments": linked_attachment_list("income_sheet", sheet.id),
            "records": [{
        "id": r.id, "line_no": r.line_no, "occurred_on": r.occurred_on,
        "amount": money(r.amount), "category": r.category, "source_note": r.source_note,
        "remark": r.remark,
    } for r in sheet.records.all()]}


def _get_sheet(sheet_id: int, *, for_update: bool = False) -> IncomeSheet:
    sheets = IncomeSheet.objects.filter(id=sheet_id, deleted_at__isnull=True)
    sheets = sheets.select_for_update() if for_update else sheets.select_related("account")
    sheet = sheets.first()
    if sheet is None:
        raise ApiError("NOT_FOUND", "收入表不存在", 404)
    return sheet


def _flow(data: dict) -> ApprovalFlow:
    try:
        return ApprovalFlow.objects.get(id=int(data.get("approval_flow_id")), scope="INCOME",
                                        is_active=True)
    except (TypeError, ValueError, ApprovalFlow.DoesNotExist) as exc:
        raise ApiError("INVALID_VALUE", "审批流程不可用") from exc


def _origin_of(data, user) -> IncomeSheet | None:
    """新建收入表时的原单关联：只能是本人提交且已失败的收入表（REQ-FUNC-271/273）。"""
    raw = data.get("origin_id")
    if raw in (None, ""):
        return None
    try:
        origin_id = int(raw)
    except (TypeError, ValueError) as exc:
        raise ApiError("INVALID_VALUE", "origin_id 不合法") from exc
    origin = IncomeSheet.objects.filter(id=origin_id, submitted_by=user, status="REJECTED").first()
    if origin is None:
        raise ApiError("INVALID_VALUE", "原收入表不存在或不可关联")
    return origin


_ = (uuid, timezone)
