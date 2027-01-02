"""审批视图（IFC-080~082、IFC-402~407）。"""
from django.db import transaction
from django.db.models import Exists, OuterRef, Prefetch, ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import AuditActor, AuditService
from apps.core.errors import ApiError
from apps.core.permissions import IsAdmin, IsCommitteeMember, IsMember, IsMemberOrAdmin
from apps.core.serializers import page_response

from .flow_admin import flow_page, flow_view, members
from .models import ApprovalAction, ApprovalFlow, ApprovalInstance, ApprovalStep, StepApprover
from .services import ApprovalEngine, _flow_steps, subject_title

MAX_STEPS = 50
STRATEGIES = {"ANY", "ALL"}


def _approver_label(user_id: int) -> dict:
    from apps.accounts.directory import person_refs
    from apps.committee.services import CommitteeQuery

    ref = person_refs([user_id]).get(user_id) or {
        "id": user_id, "display_name": f"用户#{user_id}", "real_name": "",
        "nickname": "", "avatar_url": None, "account_no": "",
    }
    labels = CommitteeQuery.identity_labels(user_id)
    return {**ref, "identity_label": labels[0] if labels else "业委会成员"}


def _locked_flow(request, flow_id):
    flow = ApprovalFlow.objects.select_for_update().filter(id=flow_id).first()
    if flow is None:
        raise ApiError("NOT_FOUND", "流程不存在", 404)
    data = request.data or {}
    if "expected_version" in data and data["expected_version"] != flow.updated_at.isoformat():
        raise ApiError("FLOW_CHANGED", "其他管理员已修改该流程，请重新载入后核对。", 409)
    return flow


def _name(value, *, step=False):
    name = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(name) <= 60:
        if step:
            raise ApiError("INVALID_STEPS", "步骤名称须为 1~60 字符", 422)
        raise ApiError("INVALID_VALUE", "流程名称须为 1~60 字符")
    return name


def _ids(values):
    if not isinstance(values, list):
        raise ApiError("INVALID_STEPS", "审批人名单格式不正确", 422)
    ids = {}
    for value in values:
        if type(value) not in (int, str) or not str(value).isdecimal() or len(str(value)) > 19:
            raise ApiError("INVALID_STEPS", "审批人编号不正确", 422)
        ids[int(value)] = None
    return list(ids)


def _validate_flow_payload(data: dict, scope: str, mode: str, flow: ApprovalFlow | None = None):
    """校验并返回步骤列表；返回 None 表示本次不修改步骤。"""
    if (not isinstance(scope, str) or not isinstance(mode, str)
            or scope not in dict(ApprovalFlow.SCOPES) or mode not in dict(ApprovalFlow.MODES)):
        raise ApiError("INVALID_VALUE", "适用范围或审批方式无效")
    raw_steps = data.get("steps")
    approver_ids = data.get("approver_ids")
    if mode == "HALF_MAJORITY":
        if scope != "RESOLUTION":
            raise ApiError("INVALID_VALUE", "仅决议可使用半数以上参与者同意方式")
        # 半数同意由全体业委会成员投票判定，不设审批人；允许审批人会让决议错误地
        # 落入 /approval/tasks 待办，审批人点"同意"时又被 decide() 以 USE_VOTE_ENDPOINT 拒绝。
        if raw_steps or approver_ids:
            raise ApiError("INVALID_VALUE", "半数以上参与者同意的决议由全体业委会成员投票，不得设置审批人")
        return []

    validate_only = raw_steps is None and approver_ids is None and flow is not None
    if validate_only:
        if flow.mode != mode:
            raise ApiError("INVALID_STEPS", "切换为指定负责人审批时请配置审批步骤", 422)
        if flow.is_active or data.get("is_active") is not True:
            return None
        # 重新启用时验证原名单，但不重建步骤或迁移旧版单步配置。
        raw_steps = _flow_steps(flow)
    if raw_steps is None:
        ids = _ids(approver_ids or [])
        if not ids:
            raise ApiError("INVALID_VALUE", "指定负责人流程须至少一名审批人")
        raw_steps = [{"name": str(data.get("name") or (flow.name if flow else "") or "审批"),
                      "strategy": "ANY", "approver_ids": ids}]

    if not isinstance(raw_steps, list) or not (1 <= len(raw_steps) <= MAX_STEPS):
        raise ApiError("INVALID_STEPS", f"步骤须为 1~{MAX_STEPS} 个", 422)
    eligible = set(members().values_list("user_id", flat=True))
    steps = []
    for index, item in enumerate(raw_steps):
        if not isinstance(item, dict):
            raise ApiError("INVALID_STEPS", "步骤格式不合法", 422)
        name = _name(item.get("name"), step=True)
        strategy = item.get("strategy") or "ANY"
        if not isinstance(strategy, str) or strategy not in STRATEGIES:
            raise ApiError("INVALID_STEPS", "步骤策略须为 ANY 或 ALL", 422)
        ids = _ids(item.get("approver_ids") or [])
        if not ids:
            raise ApiError("INVALID_STEPS", f"第 {index + 1} 步至少选择一名审批人", 422)
        if not eligible.issuperset(ids):
            raise ApiError("APPROVER_NOT_COMMITTEE_MEMBER",
                           f"第 {index + 1} 步含无审批资格的人员，请重新选择现任业委会成员", 422)
        steps.append({"order": index + 1, "name": name, "strategy": strategy, "approver_ids": ids})
    return None if validate_only else steps


def _save_steps(flow: ApprovalFlow, steps: list[dict]) -> None:
    flow.steps.all().delete()
    # FlowApprover 为 deprecated 旧结构：改配置时同步清空，避免两套审批人并存
    flow.approvers.all().delete()
    for item in steps:
        step = ApprovalStep.objects.create(flow=flow, order=item["order"], name=item["name"],
                                           strategy=item["strategy"])
        StepApprover.objects.bulk_create([StepApprover(step=step, user_id=uid)
                                          for uid in item["approver_ids"]])


class AdminFlowListCreateView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return flow_page(request)

    @transaction.atomic
    def post(self, request):
        data = request.data or {}
        scope = data.get("scope")
        mode = data.get("mode", "DESIGNATED")
        name = _name(data.get("name"))
        steps = _validate_flow_payload(data, scope, mode)
        flow = ApprovalFlow.objects.create(scope=scope, name=name, mode=mode)
        _save_steps(flow, steps or [])
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="APPROVAL_FLOW_CHANGED", object_type="approval_flow",
                            object_id=str(flow.id), result="SUCCESS",
                            detail={"op": "create", "steps_count": len(steps or [])})
        return Response(flow_view(flow), status=status.HTTP_201_CREATED)


class AdminFlowDetailView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, flow_id: int):
        flow = ApprovalFlow.objects.filter(id=flow_id).first()
        if flow is None:
            raise ApiError("NOT_FOUND", "流程不存在", 404)
        return Response(flow_view(flow))

    @transaction.atomic
    def put(self, request, flow_id: int):
        flow = _locked_flow(request, flow_id)
        data = request.data or {}
        scope = data.get("scope", flow.scope)
        mode = data.get("mode", flow.mode)
        steps = _validate_flow_payload(data, scope, mode, flow)
        flow.scope = scope
        flow.mode = mode
        if "name" in data:
            flow.name = _name(data["name"])
        if "is_active" in data:
            if not isinstance(data["is_active"], bool):
                raise ApiError("INVALID_VALUE", "启用状态无效")
            flow.is_active = data["is_active"]
        flow.save()
        if steps is not None:
            _save_steps(flow, steps)
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="APPROVAL_FLOW_CHANGED", object_type="approval_flow",
                            object_id=str(flow.id), result="SUCCESS",
                            detail={"op": "update", "steps_count": flow.steps.count()})
        return Response(flow_view(flow))

    @transaction.atomic
    def delete(self, request, flow_id: int):
        flow = _locked_flow(request, flow_id)
        # 物理删除；被审批记录引用时（ApprovalInstance.flow 为 PROTECT）只能停用，
        # 否则历史审批单会失去流程归属。
        used = ApprovalInstance.objects.filter(flow=flow).count()
        if used:
            raise ApiError("FLOW_IN_USE",
                           f"该流程已被 {used} 条审批记录使用，不能删除；如不再使用，请停用该流程",
                           409, {"count": used})
        name = flow.name
        try:
            flow.delete()
        except ProtectedError as exc:
            raise ApiError("FLOW_IN_USE", "该流程已被审批记录使用，不能删除；如不再使用，请停用该流程",
                           409) from exc
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="APPROVAL_FLOW_CHANGED", object_type="approval_flow",
                            object_id=str(flow_id), result="SUCCESS",
                            detail={"op": "delete", "name": name})
        return Response(status=status.HTTP_204_NO_CONTENT)


class FlowOptionListView(APIView):
    permission_classes = [IsCommitteeMember]

    def get(self, request):
        scope = request.query_params.get("scope")
        if scope not in {"RESOLUTION", "EXPENSE", "INCOME"}:
            raise ApiError("INVALID_QUERY", "scope 必填")
        rows = ApprovalFlow.objects.filter(scope=scope, is_active=True).order_by("id")
        return Response([{
            "id": f.id, "name": f.name, "mode": f.mode, "step_count": f.steps.count(),
            "steps": [{"order": s.order, "name": s.name, "strategy": s.strategy,
                       "approvers": [_approver_label(a.user_id) for a in s.approvers.all()]}
                      for s in f.steps.order_by("order")],
            "approvers": [_approver_label(a.user_id) for a in f.approvers.all()],
        } for f in rows])


def _task_page(data, request, page, size):
    """在有权查看的任务内区分收入与历史支出，先筛选再分页。"""
    from apps.claims.models import Claim
    from apps.income.models import IncomeSheet
    from apps.ledger.models import HistoricalExpenseBatch

    def subjects(kind, rows, model):
        ids = [r["subject_id"] for r in rows if r["subject_type"] == kind]
        return model.objects.select_related("account").in_bulk(ids)

    kind = request.query_params.get("kind")
    if kind in ("REIMBURSEMENT", "ADVANCE", "SETTLEMENT"):
        ids = set(Claim.objects.filter(type=kind, pk__in=[
            r["subject_id"] for r in data if r["subject_type"] == "claim"
        ]).values_list("pk", flat=True))
        data = [r for r in data if r["subject_type"] == "claim" and r["subject_id"] in ids]
    elif kind:
        data = [r for r in data if r["subject_type"] == kind]
    rows = data[(page - 1) * size:page * size]
    if request.query_params.get("summary") == "1":
        sources = {"claim": subjects("claim", rows, Claim),
                   "income_sheet": subjects("income_sheet", rows, IncomeSheet),
                   "historical_expense_batch": subjects("historical_expense_batch", rows, HistoricalExpenseBatch)}
        for item in rows:
            obj = sources.get(item["subject_type"], {}).get(item["subject_id"])
            if obj:
                item["amount"] = str(obj.amount if isinstance(obj, Claim) else obj.total_amount)
                item["account_name"] = obj.account.name if obj.account else "默认账户"
                if isinstance(obj, Claim):
                    item["claim_type"] = obj.type
                    item["category"] = obj.category
    return Response({"count": len(data), "page": page, "page_size": size, "results": rows})


class TaskListView(APIView):
    permission_classes = [IsCommitteeMember]

    def get(self, request):
        from .models import ApprovalStepState

        view = request.query_params.get("view", "todo")
        scope = request.query_params.get("scope")
        if view not in {"todo", "handled"}:
            raise ApiError("INVALID_QUERY", "view 仅支持 todo 或 handled")
        if scope and scope not in {"RESOLUTION", "EXPENSE", "INCOME"}:
            raise ApiError("INVALID_QUERY", "scope 不合法")
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
            page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 100)
        except (TypeError, ValueError):
            raise ApiError("INVALID_QUERY", "分页参数须为整数") from None
        if view == "handled":
            return self._handled(request, scope, page, page_size)

        # 多人审批尚待其他人处理时，本人已操作的当前步骤不再属于个人待办。
        acted = ApprovalAction.objects.filter(
            instance_id=OuterRef("pk"), step_order=OuterRef("current_step_order"),
            actor=request.user, action__in=["APPROVE", "REJECT"],
        )
        qs = (ApprovalInstance.objects.filter(status="PENDING").exclude(Exists(acted))
              .exclude(scope__in=["EXPENSE", "INCOME"], submitter=request.user)
              .select_related("submitter").order_by("submitted_at", "id"))
        if scope:
            qs = qs.filter(scope=scope)
        rows = []
        for instance in qs:
            step = (ApprovalStepState.objects.filter(instance=instance,
                                                     step_order=instance.current_step_order).first())
            if step is None or request.user.id not in (step.approver_ids or []):
                continue
            rows.append((instance, step))
        from apps.accounts.directory import person_refs

        submitter_refs = person_refs([i.submitter_id for i, _ in rows])
        data = [{
            "instance_id": i.id, "scope": i.scope, "subject_type": i.subject_type,
            "subject_id": i.subject_id, "subject_title": subject_title(i.subject_type, i.subject_id),
            "submitter": submitter_refs.get(i.submitter_id),
            "submitter_label": (submitter_refs.get(i.submitter_id) or {}).get(
                "display_name", i.submitter.identity_label),
            "submitted_at": i.submitted_at,
            "step_order": step.step_order, "step_name": step.name, "step_strategy": step.strategy,
            "step_reached_at": step.reached_at, "step_count": len(i.flow_snapshot.get("steps") or []),
        } for i, step in rows]
        return _task_page(data, request, page, page_size)

    def _handled(self, request, scope, page, page_size):
        own_actions = (ApprovalAction.objects.filter(actor=request.user, action__in=["APPROVE", "REJECT"])
                       .select_related("step_state").order_by("-acted_at", "-id"))
        qs = (ApprovalInstance.objects.filter(actions__actor=request.user,
                                              actions__action__in=["APPROVE", "REJECT"])
              .select_related("submitter")
              .prefetch_related(Prefetch("actions", queryset=own_actions, to_attr="handled_actions"),
                                "step_states")
              .distinct())
        if scope:
            qs = qs.filter(scope=scope)
        rows = []
        for instance in qs:
            action = instance.handled_actions[0]
            steps = instance.step_states.all()
            current_step = next((s for s in steps if s.step_order == instance.current_step_order), None)
            own_step = action.step_state
            if own_step is None and action.step_order is not None:
                own_step = next((s for s in steps if s.step_order == action.step_order), None)
            rows.append((instance, action, current_step, own_step))
        rows.sort(key=lambda row: (row[1].acted_at, row[0].id), reverse=True)

        from apps.accounts.directory import person_refs

        submitter_refs = person_refs([i.submitter_id for i, _, _, _ in rows])
        data = []
        for instance, action, current_step, own_step in rows:
            submitter = submitter_refs.get(instance.submitter_id)
            data.append({
                "instance_id": instance.id, "scope": instance.scope,
                "subject_type": instance.subject_type, "subject_id": instance.subject_id,
                "subject_title": subject_title(instance.subject_type, instance.subject_id),
                "submitter": submitter,
                "submitter_label": (submitter or {}).get("display_name",
                                                        instance.submitter.identity_label),
                "submitted_at": instance.submitted_at, "status": instance.status,
                "step_order": current_step.step_order if current_step else None,
                "step_name": current_step.name if current_step else None,
                "step_strategy": current_step.strategy if current_step else None,
                "my_action": action.action, "my_acted_at": action.acted_at,
                "my_comment": action.comment,
                "my_step_order": own_step.step_order if own_step else action.step_order,
                "my_step_name": own_step.name if own_step else None,
            })
        return _task_page(data, request, page, page_size)


class InstanceDecisionView(APIView):
    permission_classes = [IsCommitteeMember]

    def post(self, request, instance_id: int):
        data = request.data or {}
        if not isinstance(data, dict):
            raise ApiError("INVALID_SIGNATURE", "审批签字参数须为对象")
        if data.get("save_signature") is True and "save_expected_version" not in data:
            raise ApiError("INVALID_SIGNATURE", "请重新读取保存的签字后确认")
        ApprovalEngine.decide(instance_id, request.user, data.get("action"),
                              str(data.get("comment", "")), signature=data.get("drawing"),
                              template_version=data.get("template_version"),
                              signature_confirmed=data.get("signature_confirmed", False),
                              save_signature=data.get("save_signature", False),
                              save_expected_version=data.get("save_expected_version"),
                              step_order=data.get("step_order"))
        return Response(ApprovalEngine.timeline(instance_id, request.user), headers={"Cache-Control": "no-store"})


class InstanceDetailView(APIView):
    permission_classes = [IsMemberOrAdmin]

    def get(self, request, instance_id: int):
        timeline = ApprovalEngine.timeline(instance_id, request.user)
        if request.query_params.get("document") == "1":
            from .documents import capture_subject_document

            instance = ApprovalInstance.objects.get(pk=instance_id)
            document = instance.document_snapshot
            # 只有审批中的单据可读取实时正文，结束后不把重新编辑的内容当成旧轮次。
            if not document and instance.status == "PENDING":
                document = capture_subject_document(instance)
            if document:
                start = request.query_params.get("offset", "0")
                if not start.isdecimal() or len(start) > 6:
                    raise ApiError("INVALID_QUERY", "明细位置不合法")
                details = document.get("details", [])
                timeline["document"] = {**document, "detail_count": len(details),
                                        "details": details[int(start):int(start) + 30]}
        return Response(timeline, headers={"Cache-Control": "no-store"})


class SignatureTemplateView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        from .signatures import current_template, template_view
        return Response(template_view(current_template(request.user.id)), headers={"Cache-Control": "no-store"})

    def put(self, request):
        from .signatures import save_template, template_view
        if not isinstance(request.data, dict):
            raise ApiError("INVALID_SIGNATURE", "签字参数须为对象")
        if "expected_version" not in request.data:
            raise ApiError("INVALID_SIGNATURE", "缺少签字版本，请重新读取")
        row = save_template(request.user.id, request.data.get("drawing"), request.data["expected_version"])
        return Response(template_view(row), headers={"Cache-Control": "no-store"})

    def delete(self, request):
        from .signatures import delete_template
        if not isinstance(request.data, dict):
            raise ApiError("INVALID_SIGNATURE", "签字参数须为对象")
        delete_template(request.user.id, request.data.get("expected_version"))
        return Response(status=204, headers={"Cache-Control": "no-store"})


class InstancePdfView(APIView):
    permission_classes = [IsMemberOrAdmin]

    def get(self, request, instance_id: int):
        from django.http import FileResponse
        from .pdf import build_approval_document, render_approval_pdf
        document = build_approval_document(instance_id, request.user)
        stream = render_approval_pdf(document)
        response = FileResponse(stream, content_type="application/pdf", as_attachment=True,
                                filename=f"approval-{instance_id}-r{document['revision']}.pdf")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
