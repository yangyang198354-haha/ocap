"""报销视图（IFC-100~104）。"""
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.approval.models import ApprovalFlow
from apps.approval.services import ApprovalEngine
from apps.committee.services import CommitteeQuery
from apps.core.attachments import AttachmentService, count_limit, linked_attachment_list
from apps.core.audit import AuditActor, AuditService
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.core.money import money
from apps.core.permissions import IsAdmin, IsCommitteeMember, IsIncomeMember, IsMember
from apps.core.serializers import page_response
from apps.ledger.categories import expense_name
from apps.ledger.services import AccountService

from .models import Claim



def claim_view(claim: Claim, *, with_approval: bool = True) -> dict:
    data = {
        "id": claim.id, "type": claim.type, "category": claim.category, "amount": money(claim.amount), "reason": claim.reason,
        "occurred_on": claim.occurred_on, "expected_usage": claim.expected_usage,
        "expected_settle_on": claim.expected_settle_on, "advance_id": claim.advance_id,
        "settlement_id": claim.settlement_id, "status": claim.status, "revision": claim.revision,
        "ledger_posted": claim.ledger_posted, "created_at": claim.created_at,
        "decided_at": claim.decided_at, "submitter_id": claim.submitter_id,
        "attachments": linked_attachment_list("claim", claim.id),
        "origin_id": claim.origin_id,
        "account_id": claim.account_id,
        "account_name": claim.account.name if claim.account_id else None,
        "reopened_by_id": claim.reissued.order_by("id").values_list("id", flat=True).first(),
    }
    if with_approval:
        data["approval_instance_id"] = ApprovalEngine.instance_id_of("claim", claim.id)
    return data


class ClaimSerializer:
    def __init__(self, rows, many=False, context=None):
        rows = rows if many else [rows]
        self.data = [claim_view(r, with_approval=bool((context or {}).get("with_approval"))) for r in rows]


def _parse_amount(raw, limit: Decimal | None = None) -> Decimal:
    try:
        amount = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ApiError("INVALID_VALUE", "金额格式不正确") from exc
    if limit is None:
        limit = SystemConfig.amount_max()
    if amount < Decimal("0.01") or amount > limit:
        raise ApiError("INVALID_VALUE", f"金额须在 0.01~{limit:.2f} 之间（当前上限 {limit:.2f} 元）",
                       400, {"max_amount": f"{limit:.2f}"})
    if amount.as_tuple().exponent < -2:
        raise ApiError("INVALID_VALUE", "金额最多两位小数")
    return amount


def _parse_invoice_ids(values, *, required=False) -> list:
    if required and not values:
        raise ApiError("INVALID_VALUE", "报销须上传至少一张发票")
    if len(values) > int(count_limit("INVOICE")):
        raise ApiError("ATTACHMENT_LIMIT", "附件数量超过上限")
    parsed = []
    for raw in values:
        try:
            parsed.append(uuid.UUID(str(raw)))
        except ValueError as exc:
            raise ApiError("ATTACHMENT_LIMIT", "附件 id 不合法") from exc
    return parsed


def _flow(data: dict, scope: str) -> ApprovalFlow:
    try:
        return ApprovalFlow.objects.get(id=int(data.get("approval_flow_id")), scope=scope,
                                        is_active=True)
    except (TypeError, ValueError, ApprovalFlow.DoesNotExist) as exc:
        raise ApiError("INVALID_VALUE", "审批流程不可用") from exc


def _applicant_labels(user) -> str:
    return ",".join(CommitteeQuery.identity_labels(user.id))


def _origin_of(data: dict, user, claim_type: str) -> Claim | None:
    """新建申请时的原单关联：只能是本人同类型且已失败的申请（REQ-FUNC-271/273）。"""
    raw = data.get("origin_id")
    if raw in (None, ""):
        return None
    try:
        origin_id = int(raw)
    except (TypeError, ValueError) as exc:
        raise ApiError("INVALID_VALUE", "origin_id 不合法") from exc
    origin = Claim.objects.filter(id=origin_id, submitter=user, type=claim_type,
                                  status="REJECTED").first()
    if origin is None:
        raise ApiError("INVALID_VALUE", "原申请不存在或不可关联")
    return origin


class ReimbursementCreateView(APIView):
    permission_classes = [IsCommitteeMember]

    def post(self, request):
        data = request.data or {}
        amount = _parse_amount(data.get("amount"))
        reason = str(data.get("reason", "")).strip()
        if not (1 <= len(reason) <= 500):
            raise ApiError("INVALID_VALUE", "事由须为 1~500 字符")
        try:
            occurred_on = parse_date(str(data.get("occurred_on", "")))
        except ValueError:  # DEF-025：日期不存在（如 2026-02-30）
            occurred_on = None
        if occurred_on is None:
            raise ApiError("INVALID_VALUE", "请填写费用发生日期")
        if occurred_on > date.today():
            raise ApiError("INVALID_VALUE", "发生日期不得晚于今日")
        invoice_ids = _parse_invoice_ids(data.get("invoice_ids") or [], required=True)
        flow = _flow(data, "EXPENSE")
        origin = _origin_of(data, request.user, "REIMBURSEMENT")
        account = AccountService.resolve_account(data.get("account_id"))
        with transaction.atomic():
            claim = Claim.objects.create(type="REIMBURSEMENT", submitter=request.user,
                                         applicant_labels=_applicant_labels(request.user),
                                         category=expense_name(data.get("category")), amount=amount, reason=reason, occurred_on=occurred_on,
                                         account=account, origin=origin)
            AttachmentService.link(invoice_ids, linked_type="claim", linked_id=str(claim.id),
                                   purpose="INVOICE", owner=request.user)
            ApprovalEngine.submit(scope="EXPENSE", subject_type="claim", subject_id=claim.id,
                                  flow_id=flow.id, submitter=request.user)
            AuditService.record(actor=AuditActor("MEMBER", request.user.id,
                                                 request.user.identity_label),
                                action="CLAIM_SUBMITTED", object_type="claim",
                                object_id=str(claim.id), result="SUCCESS",
                                detail={"type": "REIMBURSEMENT",
                                        "origin_id": origin.id if origin else None})
        return Response(claim_view(claim), status=status.HTTP_201_CREATED)


class AdvanceCreateView(APIView):
    permission_classes = [IsCommitteeMember]

    def post(self, request):
        data = request.data or {}
        amount = _parse_amount(data.get("amount"))
        reason = str(data.get("reason", "")).strip()
        if not (1 <= len(reason) <= 500):
            raise ApiError("INVALID_VALUE", "事由须为 1~500 字符")
        expected_usage = str(data.get("expected_usage", "")).strip()
        if not (1 <= len(expected_usage) <= 200):
            raise ApiError("INVALID_VALUE", "资金用途须为 1~200 字符")
        try:
            expected_settle_on = parse_date(str(data.get("expected_settle_on", "")))
        except ValueError:  # DEF-025：日期不存在（如 2026-02-30）
            expected_settle_on = None
        if expected_settle_on is None or expected_settle_on <= date.today():
            raise ApiError("INVALID_VALUE", "预计核销日期须晚于今日")
        flow = _flow(data, "EXPENSE")
        origin = _origin_of(data, request.user, "ADVANCE")
        account = AccountService.resolve_account(data.get("account_id"))
        with transaction.atomic():
            claim = Claim.objects.create(type="ADVANCE", submitter=request.user,
                                         applicant_labels=_applicant_labels(request.user),
                                         category=expense_name(data.get("category")), amount=amount, reason=reason,
                                         expected_usage=expected_usage,
                                         expected_settle_on=expected_settle_on,
                                         account=account, origin=origin)
            ApprovalEngine.submit(scope="EXPENSE", subject_type="claim", subject_id=claim.id,
                                  flow_id=flow.id, submitter=request.user)
            AuditService.record(actor=AuditActor("MEMBER", request.user.id,
                                                 request.user.identity_label),
                                action="CLAIM_SUBMITTED", object_type="claim",
                                object_id=str(claim.id), result="SUCCESS",
                                detail={"type": "ADVANCE",
                                        "origin_id": origin.id if origin else None})
        return Response(claim_view(claim), status=status.HTTP_201_CREATED)


class SettlementCreateView(APIView):
    permission_classes = [IsIncomeMember]

    def post(self, request):
        data = request.data or {}
        reason = str(data.get("reason", "")).strip()
        if not (1 <= len(reason) <= 500):
            raise ApiError("INVALID_VALUE", "事由须为 1~500 字符")
        flow = _flow(data, "EXPENSE")
        try:
            advance_id = int(data["advance_id"])
        except (KeyError, TypeError, ValueError):
            raise ApiError("INVALID_VALUE", "缺少 advance_id") from None
        reimbursement_ids = data.get("reimbursement_ids") or []
        if not isinstance(reimbursement_ids, list) or not (1 <= len(reimbursement_ids) <= 50):
            raise ApiError("INVALID_VALUE", "reimbursement_ids 须为 1~50 个")
        with transaction.atomic():
            advance = Claim.objects.select_for_update().filter(id=advance_id, type="ADVANCE",
                                           status="APPROVED").first()
            if advance is None:
                raise ApiError("INVALID_VALUE", "借款不存在或未通过审批")
            if advance.settlement_id is not None:
                raise ApiError("SETTLED", "该借款已结算", 409)
            account = AccountService.resolve_account(advance.account_id)
            requested = data.get("account_id")
            if requested not in (None, "") and str(requested) != str(account.id):
                raise ApiError("ACCOUNT_MISMATCH", "核销须使用原预借账户")
            reimbursements = list(Claim.objects.select_for_update().filter(id__in=reimbursement_ids,
                                                       type="REIMBURSEMENT",
                                                       status="APPROVED"))
            if len(reimbursements) != len(reimbursement_ids):
                raise ApiError("INVALID_VALUE", "存在无效或重复的报销单")
            if any(r.settlement_id is not None for r in reimbursements):
                raise ApiError("SETTLED", "部分报销单已结算", 409)
            if any((r.account_id or AccountService.default_account().id) != account.id
                   for r in reimbursements):
                raise ApiError("ACCOUNT_MISMATCH", "只能关联原预借账户下的报销单")
            total_reimburse = sum((r.amount for r in reimbursements), Decimal("0.00"))
            # 差额 = 实际花费合计 − 预借额；负数即"多退"（REQ-FUNC-058），审批通过后冲减支出
            amount = total_reimburse - advance.amount
            settlement = Claim.objects.create(type="SETTLEMENT", submitter=request.user,
                                              applicant_labels=_applicant_labels(request.user),
                                              category=expense_name(data.get("category", advance.category)),
                                              amount=amount, reason=reason, advance_id=advance_id, account=account)
            advance.settlement_id = settlement.id
            advance.save(update_fields=["settlement_id", "updated_at"])
            Claim.objects.filter(id__in=[r.id for r in reimbursements]).update(
                settlement_id=settlement.id)
            ApprovalEngine.submit(scope="EXPENSE", subject_type="claim", subject_id=settlement.id,
                                  flow_id=flow.id, submitter=request.user)
        return Response(claim_view(settlement), status=status.HTTP_201_CREATED)


class ClaimListView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        qs = Claim.objects.select_related("submitter", "account").order_by("-created_at")
        scope = request.query_params.get("scope", "mine")
        if scope == "mine":
            qs = qs.filter(submitter=request.user)
        elif scope == "todo":
            qs = _todo_qs(request.user)
        else:
            raise ApiError("INVALID_VALUE", "scope 不合法")
        for param in ("type", "status"):
            value = request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        if request.query_params.get("unsettled") == "1":
            qs = qs.filter(settlement_id__isnull=True)
        return page_response(qs, request, ClaimSerializer)


def _todo_qs(user):
    from apps.approval.services import ApprovalEngine

    ids = ApprovalEngine.pending_subject_ids("claim", user.id)
    return Claim.objects.filter(id__in=ids)


class ClaimDetailView(APIView):
    permission_classes = [IsMember]

    def get(self, request, claim_id: int):
        claim = Claim.objects.select_related("account").filter(id=claim_id).first()
        if claim is None:
            raise ApiError("NOT_FOUND", "申请不存在", 404)
        if claim.submitter_id == request.user.id:
            return Response(claim_view(claim))
        from apps.approval.services import ApprovalEngine

        instance = ApprovalEngine.pending_instance("claim", claim.id)
        approver_ids = (instance.flow_snapshot.get("approver_ids") or []) if instance else []
        if request.user.id in approver_ids:
            return Response(claim_view(claim))
        if CommitteeQuery.is_member(request.user.id):
            return Response(claim_view(claim))
        raise ApiError("FORBIDDEN", "无权查看", 403)


class ClaimWithdrawView(APIView):
    permission_classes = [IsMember]

    def post(self, request, claim_id: int):
        claim = Claim.objects.filter(id=claim_id, submitter=request.user).first()
        if claim is None:
            raise ApiError("NOT_FOUND", "申请不存在或非本人提交", 404)
        if claim.status != "PENDING":
            raise ApiError("ALREADY_DECIDED", "该申请已处理", 409)
        instance = ApprovalEngine.pending_instance("claim", claim.id)
        if instance is None:
            raise ApiError("NOT_FOUND", "审批实例不存在", 404)
        ApprovalEngine.withdraw(instance.id, request.user)
        claim.refresh_from_db()
        AuditService.record(actor=AuditActor("MEMBER", request.user.id, request.user.identity_label),
                            action="CLAIM_WITHDRAWN", object_type="claim",
                            object_id=str(claim.id), result="SUCCESS")
        return Response(claim_view(claim))


class ClaimResubmitView(APIView):
    permission_classes = [IsMember]

    def post(self, request, claim_id: int):
        claim = Claim.objects.filter(id=claim_id, submitter=request.user).first()
        if claim is None:
            raise ApiError("NOT_FOUND", "申请不存在或非本人提交", 404)
        if claim.type == "SETTLEMENT":
            raise ApiError("NOT_RESUBMITTABLE", "核销不支持重新提交，请重新发起", 409)
        # REQ-FUNC-269/270：审批失败即终局，仅撤回后可在原单重提
        if claim.status != "WITHDRAWN":
            raise ApiError("NOT_RESUBMITTABLE", "该申请已结束，如需再次申请请新建", 409)
        data = request.data or {}
        amount = _parse_amount(data.get("amount", claim.amount))
        reason = str(data.get("reason", claim.reason)).strip()
        if not (1 <= len(reason) <= 500):
            raise ApiError("INVALID_VALUE", "事由须为 1~500 字符")
        invoice_ids = _parse_invoice_ids(data.get("invoice_ids") or [])
        flow = _flow(data, "EXPENSE")
        with transaction.atomic():
            claim.category = expense_name(data.get("category", claim.category))
            claim.amount = amount
            claim.reason = reason
            claim.status = "PENDING"
            claim.decided_at = None
            claim.revision += 1
            claim.save()
            if invoice_ids:
                AttachmentService.link(invoice_ids, linked_type="claim", linked_id=str(claim.id),
                                       purpose="INVOICE", owner=request.user)
            ApprovalEngine.resubmit(scope="EXPENSE", subject_type="claim", subject_id=claim.id,
                                    flow_id=flow.id, submitter=request.user, revision=claim.revision)
        return Response(claim_view(claim))


class AdminClaimListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        qs = Claim.objects.select_related("submitter", "account").order_by("-created_at")
        for param in ("type", "status"):
            value = request.query_params.get(param)
            if value:
                qs = qs.filter(**{param: value})
        return page_response(qs, request, ClaimSerializer, with_approval=True)
