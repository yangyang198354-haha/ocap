"""MOD-SIG-08：首次签字固定本轮业务正文与附件清单。"""
from apps.core.attachments import linked_attachment_list
from apps.core.errors import ApiError


def _text(value):
    return "" if value is None else str(value)


def capture_subject_document(instance) -> dict:
    kind, subject_id = instance.subject_type, instance.subject_id
    fields, details = [], []
    if kind == "resolution":
        from apps.resolutions.models import Resolution
        row = Resolution.objects.filter(id=subject_id).first()
        if row is not None:
            title, label = row.title, "业委会决议"
            fields = [("正文", row.content), ("审批模式", row.get_approval_mode_display())]
    elif kind == "claim":
        from apps.claims.models import Claim
        row = Claim.objects.select_related("account").filter(id=subject_id).first()
        if row is not None:
            title, label = row.reason, row.get_type_display()
            fields = [("金额", row.amount), ("支出类型", row.category), ("事由", row.reason), ("发生日期", row.occurred_on),
                      ("用途", row.expected_usage), ("预计结算日期", row.expected_settle_on),
                      ("申请人", row.applicant_labels), ("账户", row.account.name if row.account else "默认账户")]
            if row.type == "SETTLEMENT":
                advance = Claim.objects.filter(id=row.advance_id).first()
                reimbursements = list(Claim.objects.filter(settlement_id=row.id, type="REIMBURSEMENT").order_by("id"))
                fields += [("借款单编号", row.advance_id),
                           ("借款金额", advance.amount if advance else ""),
                           ("报销合计", sum((r.amount for r in reimbursements), 0)),
                           ("结算差额", row.amount)]
                details = [[("报销单编号", r.id), ("支出类型", r.category), ("金额", r.amount), ("事由", r.reason)]
                           for r in reimbursements]
    elif kind == "income_sheet":
        from apps.income.models import IncomeSheet
        row = IncomeSheet.objects.select_related("account").filter(id=subject_id).first()
        if row is not None:
            title, label = row.title or f"收入表#{row.id}", "收入表"
            fields = [("期间开始", row.period_start), ("期间结束", row.period_end),
                      ("来源", row.get_source_display()), ("录入人", row.creator_labels),
                      ("总额", row.total_amount), ("账户", row.account.name if row.account else "默认账户")]
            details = [[("行号", r.line_no), ("日期", r.occurred_on), ("金额", r.amount),
                        ("类别", r.category), ("来源说明", r.source_note), ("备注", r.remark)]
                       for r in row.records.order_by("line_no", "id")]
    elif kind == "historical_expense_batch":
        from apps.ledger.models import HistoricalExpenseBatch
        row = HistoricalExpenseBatch.objects.select_related("account").filter(id=subject_id).first()
        if row is not None:
            title, label = row.file_name, "历史支出导入批次"
            fields = [("文件名", row.file_name), ("总额", row.total_amount), ("总行数", row.total_rows),
                      ("有效行数", row.rows.exclude(status__in=["ERROR", "DUPLICATE"]).count()),
                      ("已入账行数", row.rows.filter(status="IMPORTED").count()), ("跳过行数", row.skipped_rows),
                      ("失败行数", row.failed_rows), ("账户", row.account.name if row.account else "默认账户")]
            details = [[("行号", r.line_no), ("日期", r.occurred_on), ("金额", r.amount),
                        ("类别", r.category), ("用途", r.purpose), ("备注", r.remark),
                        ("状态", r.get_status_display()), ("错误信息", r.error_message)]
                       for r in row.rows.order_by("line_no", "id")]
    else:
        raise ApiError("NOT_FOUND", "不支持的审批单据类型", 404)
    if row is None:
        raise ApiError("NOT_FOUND", "审批单据不存在", 404)
    from apps.accounts.directory import person_refs
    submitter = person_refs([instance.submitter_id]).get(instance.submitter_id) or {}
    return {"title": title, "type_label": label, "subject_id": subject_id,
            "submitter_label": submitter.get("display_name") or instance.submitter.identity_label,
            "fields": [[k, _text(v)] for k, v in fields],
            "details": [[[k, _text(v)] for k, v in line] for line in details],
            "attachments": linked_attachment_list(kind, str(subject_id))}
