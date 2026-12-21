"""小程序工作台端到端接口契约，覆盖预检无副作用与跨账户防错。"""
from decimal import Decimal

from apps.approval.models import ApprovalInstance
from apps.claims.models import Claim
from apps.income.models import IncomeSheet
from apps.ledger.models import HistoricalExpenseBatch, LedgerEntry
from tests.integration.test_multi_account_ux_api import (
    HISTORY_BASE, MultiAccountBase, history_csv, income_csv,
)


class WorkbenchTests(MultiAccountBase):
    def setUp(self):
        super().setUp()
        self.advance = self.claim("ADVANCE", 1000)
        self.receipt = self.claim("REIMBURSEMENT", 860)

    def claim(self, kind, amount, account=None):
        return Claim.objects.create(type=kind, category="公共设施维修", status="APPROVED", amount=amount, reason="维修",
                                    submitter=self.chair, account=account or self.account_b)

    def settle(self, **extra):
        return self.api("post", "/claims/settlements", {
            "reason": "核销", "advance_id": self.advance.pk, "reimbursement_ids": [self.receipt.pk],
            "approval_flow_id": self.expense_flow.id, **extra,
        }, token=self.chair_token)

    def test_original_account_and_approval_document(self):
        body = self.assert_ok(self.settle(), 201).json()
        self.assertEqual(body["account_id"], self.account_b.id)
        instance = body["approval_instance_id"]
        url = f"/approval/instances/{instance}"
        doc = self.assert_ok(self.api("get", url, {"document": 1}, token=self.approver_token)).json()["document"]
        self.assertEqual(Decimal(dict(doc["fields"])["报销合计"]), 860)
        self.assertEqual(doc["detail_count"], 1)
        other, token = self.make_user()
        self.assert_error(self.api("get", url, {"document": 1}, token=token), 403)
        self.approve(instance)
        entry = LedgerEntry.objects.get(source_type="claim", source_id=body["id"])
        self.assertEqual((entry.account_id, entry.amount), (self.account_b.pk, -140))

    def test_settlement_changes_category_without_double_counting(self):
        self.advance.ledger_posted = True
        self.advance.save(update_fields=["ledger_posted"])
        body = self.assert_ok(self.settle(category="宣传物料"), 201).json()
        self.approve(body["approval_instance_id"])
        entries = LedgerEntry.objects.filter(source_type="claim", source_id=body["id"]).order_by("seq")
        self.assertEqual(list(entries.values_list("entry_type", "amount")), [
            ("公共设施维修", -1000), ("宣传物料", 860),
        ])

    def test_mismatch_and_duplicate_rejected_before_linking(self):
        bad = self.claim("REIMBURSEMENT", 50, self.account_a)
        self.assert_error(self.settle(account_id=self.account_a.id), 400, "ACCOUNT_MISMATCH")
        self.assert_error(self.settle(reimbursement_ids=[bad.id]), 400, "ACCOUNT_MISMATCH")
        self.assert_error(self.settle(reimbursement_ids=[self.receipt.pk]*2), 400, "INVALID_VALUE")
        self.assertFalse(Claim.objects.filter(settlement_id__isnull=False).exists())
        self.assert_ok(self.settle(account_id=self.account_b.id), 201)

    def test_history_preview_then_submit(self):
        def post(path, **extra):
            rows = [["2025-01-02", "120.25", "公共设施维修", "照明", ""]]*2 + [["", "8", "x", "y", ""]]
            return self.upload(HISTORY_BASE + path, {"file": history_csv(rows),
                               "account_id": self.account_b.id, **extra}, token=self.chair_token)

        self.assert_error(post("/preview", account_id=""), 400, "INVALID_VALUE")
        preview = self.assert_ok(post("/preview")).json()
        self.assertEqual((preview["valid_count"], preview["duplicate_count"], preview["error_count"]), (1, 1, 1))
        self.assertEqual(preview["total_amount"], "120.25")
        self.assertFalse(HistoricalExpenseBatch.objects.exists())
        self.assertFalse(ApprovalInstance.objects.exists())
        self.assert_error(post("/import", approval_flow_id=self.expense_flow.id), 400, "INVALID_VALUE")
        data = {"approval_flow_id": self.income_flow.id, "preview_id": preview["preview_id"]}
        result = self.assert_ok(post("/import", **data), 201).json()
        self.assertEqual(result["batch"]["status"], "PENDING")
        self.assertFalse(LedgerEntry.objects.exists())
        self.assert_error(post("/import", **data), 409, "PREVIEW_CHANGED")
        tasks = self.assert_ok(self.api("get", "/approval/tasks", {"kind": "historical_expense_batch",
                              "summary": 1}, token=self.approver_token)).json()
        self.assertEqual(tasks["results"][0]["amount"], "120.25")
        self.assertEqual(tasks["results"][0]["account_name"], self.account_b.name)

    def test_income_preview_draft_and_summary(self):
        url = "/admin/income/sheets"
        def post(action, **extra):
            rows = [["2025-01-01", "123.45", "公共收益", "月结", ""]]
            return self.upload(url + action, {"file": income_csv(rows),
                               "account_id": self.account_b.id, **extra}, token=self.chair_token)

        preview = self.assert_ok(post("/preview")).json()
        self.assert_error(post("/preview", account_id=""), 400, "INVALID_VALUE")
        self.assertFalse(IncomeSheet.objects.exists())
        sheet = self.assert_ok(post("/import", preview_id=preview["preview_id"]), 201).json()
        self.assertEqual(sheet["status"], "DRAFT")
        detail_url = f"{url}/{sheet['id']}"
        row = {"amount": "22.50", "category": "公共收益", "occurred_on": "2025-01-01", "source_note": "月结"}
        bad = self.api("put", detail_url, {"records": [row, {**row, "amount": "错误"}]}, token=self.chair_token)
        self.assert_error(bad, 400, "INCOME_RECORD_INVALID")
        self.assertEqual(IncomeSheet.objects.get(pk=sheet["id"]).total_amount, Decimal("123.45"))
        updated = self.api("put", detail_url, {"records": [row]}, token=self.chair_token)
        self.assertEqual(self.assert_ok(updated).json()["total_amount"], "22.50")
        qs = {"account_id": self.account_b.id, "summary": 1, "status": "EFFECTIVE"}
        result = self.assert_ok(self.api("get", url, qs, token=self.chair_token)).json()
        self.assertEqual((result["summary"]["drafts"], result["count"]), (1, 0))
        response = self.api("post", f"{url}/{sheet['id']}/submit",
                            {"approval_flow_id": self.income_flow.id}, token=self.chair_token)
        self.approve(self.assert_ok(response).json()["approval_instance_id"])
        result = self.assert_ok(self.api("get", url, qs, token=self.chair_token)).json()
        self.assertEqual(result["summary"]["amount"], "22.50")
        self.assert_error(self.api("put", detail_url, {"records": [row]}, token=self.chair_token), 409, "IMMUTABLE")
        self.assertEqual(result["summary"]["drafts"], 0)
