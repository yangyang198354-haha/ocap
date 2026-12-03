"""GROUP_D integration：真实认证HTTP、ORM、审批事务、PDF及客户端契约。"""
import copy
import io
import re
from pathlib import Path
from unittest.mock import patch
from django.test import override_settings, tag
from django.urls import resolve
from apps.approval.models import ApprovalAction, ApprovalSignatureTemplate
from apps.approval.services import ApprovalEngine, _CALLBACKS
from apps.approval.documents import capture_subject_document
from apps.approval.pdf import build_approval_document
from apps.claims.models import Claim
from apps.core.models import Attachment
from apps.income.models import IncomeSheet, IncomeRecord
from apps.ledger.models import HistoricalExpenseBatch, HistoricalExpenseRow, LedgerAccount
from tests.signature_support import DRAWING, SignatureCase


@tag("integration", "approval_signature")
class SignatureApiTests(SignatureCase):
    def test_tc_int_7101_raw_unsigned_and_unconfirmed_requests_never_decide(self):
        """US382 / AC-382-01,02,03,06：不经自动补签夹具。"""
        _, instance = self.resolution()
        payloads = [{"action": "APPROVE"}, {"action": "REJECT", "signature_confirmed": False},
                    {"action": "APPROVE", "signature_confirmed": "true", "drawing": DRAWING, "step_order": 1},
                    {"action": "APPROVE", "signature_confirmed": True, "step_order": 1}]
        for payload in payloads:
            self.assert_error(self.request("post", f"/approval/instances/{instance.id}/decision", payload, self.a_token),
                              400, "SIGNATURE_REQUIRED")
        instance.refresh_from_db()
        self.assertEqual(instance.status, "PENDING")
        self.assertIsNone(instance.document_snapshot)
        self.assertFalse(instance.actions.filter(action__in=["APPROVE", "REJECT"]).exists())
        self.assert_error(self.signed(instance, drawing={**DRAWING, "strokes": []}), 400, "INVALID_SIGNATURE")

    def test_tc_int_7102_permissions_public_body_and_admin_identity(self):
        """US383 / AC-383-03,04；US386 / AC-386-04。"""
        row, instance = self.resolution()
        self.assert_ok(self.signed(instance))
        self.assert_error(self.request("get", f"/approval/instances/{instance.id}", token=self.out_token), 403)
        self.assert_error(self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.out_token), 403)
        self.assert_error(self.request("get", "/approval/signature-template", token=self.admin_token), 403)
        # 既有认证中间件把此成员写入口的管理员令牌视为未登录；仍不得代签。
        self.assert_error(self.request("post", f"/approval/instances/{instance.id}/decision", {"action": "APPROVE"}, self.admin_token), 401)
        detail = self.request("get", f"/approval/instances/{instance.id}", token=self.admin_token)
        self.assert_ok(detail)
        self.assertFalse(detail.data["can_decide"])
        public = self.request("get", f"/resolutions/{row.id}", token=self.out_token)
        self.assert_ok(public)
        self.assertNotIn("signature", str(public.data).lower())
        self.assertNotIn("data:image", str(public.data))
        self.assertEqual(detail["Cache-Control"], "no-store")

    def test_tc_int_7103_template_only_owner_and_optimistic_version(self):
        """US384 / AC-384-01,04,05。"""
        created = self.template(); self.assert_ok(created)
        version = created.data["version"]
        other = self.request("get", "/approval/signature-template?user_id=" + str(self.a.id), token=self.out_token)
        self.assertIsNone(other.data["drawing"])
        self.assert_error(self.template(expected=None), 409, "SIGNATURE_TEMPLATE_CHANGED")
        changed = copy.deepcopy(DRAWING); changed["strokes"][0][0] = [40, 50]
        updated = self.template(drawing=changed, expected=version); self.assert_ok(updated)
        self.assertNotEqual(updated.data["version"], version)
        self.assert_error(self.request("delete", "/approval/signature-template", {"expected_version": version}, self.a_token), 409)
        self.assertEqual(ApprovalSignatureTemplate.objects.filter(user=self.a).count(), 1)

    def test_tc_int_7104_reuse_requires_confirmation_and_current_owner_version(self):
        """US384 / AC-384-02,04。"""
        version = self.template().data["version"]
        _, instance = self.resolution()
        payload = {"action": "APPROVE", "template_version": version, "step_order": 1}
        self.assert_error(self.request("post", f"/approval/instances/{instance.id}/decision", payload, self.a_token), 400)
        self.assert_error(self.signed(instance, drawing=None, template_version="wrong-version"), 409)
        self.assert_error(self.signed(instance, template_version=version), 400, "INVALID_SIGNATURE")
        result = self.signed(instance, drawing=None, template_version=version)
        self.assert_ok(result)
        self.assertEqual(result.data["actions"][-1]["signature"], DRAWING)

    def test_tc_int_7105_saved_snapshot_survives_replace_delete_and_no_default_save(self):
        """US384 / AC-384-01,03,05。"""
        _, first = self.resolution()
        self.assert_ok(self.signed(first))
        self.assertFalse(ApprovalSignatureTemplate.objects.filter(user=self.a).exists())
        _, second = self.resolution()
        self.assert_ok(self.signed(second, save_signature=True, save_expected_version=None))
        template = ApprovalSignatureTemplate.objects.get(user=self.a)
        changed = copy.deepcopy(DRAWING); changed["strokes"] = [[[10, 10], [300, 180]]]
        latest = self.template(drawing=changed, expected=str(template.version)).data["version"]
        self.assert_ok(self.request("delete", "/approval/signature-template", {"expected_version": latest}, self.a_token), 204)
        for instance in [first, second]:
            document = build_approval_document(instance.id, self.chair)
            signed = [a for a in document["actions"] if a["action"] == "APPROVE"]
            self.assertEqual(signed[0]["signature"], DRAWING)

    def test_tc_int_7106_callback_failure_rolls_back_signature_template_snapshot_and_state(self):
        """US382 / AC-382-06；US384 / AC-384-01。"""
        row, instance = self.resolution()
        def fail(subject_id):
            row.title = "transaction should roll back"
            row.save(update_fields=["title"])
            raise RuntimeError("simulated business callback")
        with patch.dict(_CALLBACKS, {"resolution": {"approved": fail}}):
            with self.assertRaises(RuntimeError):
                ApprovalEngine.decide(instance.id, self.a, "APPROVE", signature=DRAWING, signature_confirmed=True,
                                      step_order=1, save_signature=True, save_expected_version=None)
        instance.refresh_from_db(); row.refresh_from_db()
        self.assertEqual((instance.status, row.title), ("PENDING", "中文签字测试单"))
        self.assertIsNone(instance.document_snapshot)
        self.assertFalse(instance.actions.filter(action="APPROVE").exists())
        self.assertFalse(ApprovalSignatureTemplate.objects.filter(user=self.a).exists())

    def test_tc_int_7107_any_all_and_reject_preserve_signed_actor_records(self):
        """US385 / AC-385-01,02,05。"""
        _, instance = self.resolution([("ALL", [self.a, self.b])])
        first = self.signed(instance); self.assert_ok(first)
        self.assertEqual(first.data["status"], "PENDING")
        self.assertEqual(len([a for a in first.data["actions"] if a["signature"]]), 1)
        final = self.signed(instance, self.b_token, "REJECT"); self.assert_ok(final)
        self.assertEqual(final.data["status"], "REJECTED")
        self.assertEqual([a["action"] for a in final.data["actions"] if a["signature"]], ["APPROVE", "REJECT"])
        _, any_instance = self.resolution([("ANY", [self.a, self.b])])
        self.assertEqual(self.signed(any_instance).data["status"], "APPROVED")
        self.assertEqual(any_instance.actions.exclude(signature=None).count(), 1)

    def test_tc_int_7108_same_actor_next_step_rejects_replayed_context(self):
        """US385 / AC-385-03。"""
        _, instance = self.resolution([("ANY", [self.a]), ("ANY", [self.a])])
        self.assertEqual(self.signed(instance).data["current_step_order"], 2)
        self.assert_error(self.signed(instance, step_order=1), 409, "APPROVAL_CONTEXT_CHANGED")
        self.assertEqual(instance.actions.filter(action="APPROVE").count(), 1)
        final = self.signed(instance); self.assert_ok(final)
        self.assertEqual([a["step_order"] for a in final.data["actions"] if a["signature"]], [1, 2])

    def test_tc_int_7109_signing_does_not_grant_step_seat_or_self_approval(self):
        """US385 / AC-385-04。"""
        _, instance = self.resolution([("ANY", [self.a]), ("ANY", [self.b])])
        self.assert_error(self.signed(instance, self.b_token), 403)
        self.assert_error(self.signed(instance, self.out_token), 403)
        instance.scope = "EXPENSE"; instance.submitter = self.a; instance.save()
        self.assert_error(self.signed(instance), 403, "SELF_APPROVAL_FORBIDDEN")

    def test_tc_int_7110_all_signed_statuses_export_real_private_pdf(self):
        """US386 / AC-386-01,02,04；US387 / AC-387-02。"""
        for status in ["PENDING", "APPROVED", "REJECTED", "WITHDRAWN"]:
            with self.subTest(status=status):
                steps = [("ANY", [self.a]), ("ANY", [self.b])] if status in {"PENDING", "WITHDRAWN"} else None
                _, instance = self.resolution(steps)
                self.assert_ok(self.signed(instance, action="REJECT" if status == "REJECTED" else "APPROVE"))
                if status == "WITHDRAWN": ApprovalEngine.withdraw(instance.id, self.chair)
                response = self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.chair_token)
                self.assert_ok(response)
                body = b"".join(response.streaming_content)
                self.assertTrue(body.startswith(b"%PDF")); self.assertIn("no-store", response["Cache-Control"])
                # 普通CI不引入pypdf；解析页数/A4在独立PDF视觉QA命令中执行。
                self.assertTrue(body.rstrip().endswith(b"%%EOF"))
                self.assertIn(b"/Type /Page", body)
                self.assertEqual(build_approval_document(instance.id, self.chair)["status"], status)

    def test_tc_int_7111_unsigned_and_bad_font_export_fail_explicitly(self):
        """US386 / AC-386-05；US388 / AC-388-01。"""
        _, instance = self.resolution()
        self.assert_error(self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.a_token), 409, "NO_SIGNED_ACTION")
        self.assert_ok(self.signed(instance))
        with override_settings(APPROVAL_PDF_FONT_PATH="nonexistent-signature-font.ttf"):
            response = self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.a_token)
        self.assert_error(response, 503, "PDF_FONT_UNAVAILABLE")
        self.assertNotEqual(response["Content-Type"], "application/pdf")

    def test_tc_int_7112_six_business_shapes_capture_full_details_and_negative_settlement(self):
        """US386 / AC-386-03。业务投影逐字段断言，不用栅格文字提取自证。"""
        account = LedgerAccount.objects.create(name="虚构资金账户")
        _, instance = self.resolution()
        for kind in ["REIMBURSEMENT", "ADVANCE", "SETTLEMENT"]:
            claim = Claim.objects.create(type=kind, submitter=self.chair, amount="-20" if kind == "SETTLEMENT" else "100",
                                         reason="测试事由", expected_usage="测试用途", account=account)
            if kind == "SETTLEMENT":
                advance = Claim.objects.create(type="ADVANCE", submitter=self.chair, amount=100, reason="借款")
                claim.advance_id = advance.id; claim.save()
                Claim.objects.create(type="REIMBURSEMENT", submitter=self.chair, amount=80, reason="结算关联明细", settlement_id=claim.id)
            instance.subject_type = "claim"; instance.subject_id = claim.id
            data = capture_subject_document(instance)
            self.assertEqual(dict(data["fields"])["账户"], "虚构资金账户")
            if kind == "SETTLEMENT":
                self.assertEqual(dict(data["fields"])["结算差额"], "-20.00")
                self.assertEqual(dict(data["details"][0])["事由"], "结算关联明细")
        sheet = IncomeSheet.objects.create(title="收入明细", submitted_by=self.chair, total_amount=88, account=account)
        IncomeRecord.objects.create(sheet=sheet, line_no=1, occurred_on="2026-01-02", amount=88, category="利息", source_note="银行", remark="末行备注")
        instance.subject_type = "income_sheet"; instance.subject_id = sheet.id
        data = capture_subject_document(instance)
        self.assertEqual(dict(data["details"][0])["备注"], "末行备注")
        batch = HistoricalExpenseBatch.objects.create(file_name="虚构历史.csv", imported_by=self.chair, total_rows=2, account=account)
        HistoricalExpenseRow.objects.create(batch=batch, line_no=2, status="ERROR", error_message="错误明细", purpose="维护")
        instance.subject_type = "historical_expense_batch"; instance.subject_id = batch.id
        data = capture_subject_document(instance)
        self.assertEqual(dict(data["details"][0])["错误信息"], "错误明细")

    def test_tc_int_7113_body_and_attachment_snapshot_not_overwritten_after_resubmit(self):
        """US384 / AC-384-05；US386 / AC-386-03；US388 / AC-388-02。"""
        row, instance = self.resolution([("ANY", [self.a]), ("ANY", [self.b])])
        attachment = Attachment.objects.create(owner_type="MEMBER", owner_id=self.chair.id, purpose="RESOLUTION",
            original_name="首次附件.pdf", content_type="application/pdf", size=321, sha256="0" * 64,
            storage_path="test-no-file", status="LINKED", linked_type="resolution", linked_id=str(row.id))
        self.assert_ok(self.signed(instance))
        ApprovalEngine.withdraw(instance.id, self.chair)
        row.title = "新标题"; row.content = "新正文"; row.save()
        attachment.original_name = "新附件名.pdf"; attachment.save()
        next_instance = ApprovalEngine.resubmit(scope="RESOLUTION", subject_type="resolution", subject_id=row.id,
                                                flow_id=instance.flow_id, submitter=self.chair, revision=1)
        self.assert_ok(self.signed(next_instance))
        old = build_approval_document(instance.id, self.chair)
        self.assertEqual(old["title"], "中文签字测试单")
        self.assertEqual(dict(old["fields"])["正文"], "正文内容")
        self.assertEqual(old["attachments"][0]["name"], "首次附件.pdf")
        self.assertEqual(ApprovalEngine.timeline(instance.id, self.chair)["subject_title"], "中文签字测试单")

    def test_tc_int_7114_both_client_routes_methods_and_decision_fields_resolve(self):
        """US382/384/386 / AC-382-01,02、384-04、386-01：解析真实客户端定义。"""
        root = Path(__file__).resolve().parents[3]
        routes = []
        for relative in ["frontend/src/shared/api.js", "miniprogram/utils/api.js", "miniprogram/utils/approvalPdf.js"]:
            source = (root / relative).read_text(encoding="utf-8")
            for match in re.finditer(r"\b(get|post|put|delete)\(\s*(['`])(/approval/(?:signature-template|instances/[^'`]+))\2", source):
                method, _, path = match.groups()
                path = re.sub(r"\$\{[^}]+\}", "1", path)
                resolved = resolve("/api/v1" + path)
                self.assertIn(method, resolved.func.view_class.http_method_names)
                self.assertTrue(callable(getattr(resolved.func.view_class, method, None)), (relative, path, method))
                routes.append((relative, method, path))
            if "api.js" in relative:
                self.assertRegex(source, r"decide:[^\n]+action, comment, \.\.\.signature")
                self.assertRegex(source, r"saveSignatureTemplate:[^\n]+expected_version:")
        self.assertGreaterEqual(len(routes), 10)
        download_source = (root / "miniprogram/utils/approvalPdf.js").read_text(encoding="utf-8")
        pdf_path = re.search(r"url:\s*apiUrl\(`([^`]+)`\)", download_source).group(1)
        pdf_path = re.sub(r"\$\{[^}]+\}", "1", pdf_path)
        self.assertEqual(pdf_path, "/approval/instances/1/pdf")
        self.assertTrue(callable(getattr(resolve("/api/v1" + pdf_path).func.view_class, "get")))
        for relative in ["frontend/src/portal/ApprovalSignature.vue", "miniprogram/components/ApprovalSignature.vue"]:
            source = (root / relative).read_text(encoding="utf-8")
            for field in ["signature_confirmed", "step_order", "template_version", "drawing", "save_expected_version"]:
                self.assertIn(field, source)
