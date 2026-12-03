"""GROUP_D e2e：替代口径为真实Bearer、多步API、实际业务ORM与PDF。"""
import copy
import os
from pathlib import Path
from django.test import tag
from apps.approval.models import ApprovalAction, ApprovalInstance
from apps.approval.services import ApprovalEngine
from apps.approval.pdf import build_approval_document
from apps.core.models import Attachment
from tests.signature_support import DRAWING, SignatureCase


@tag("e2e", "approval_signature")
class SignatureJourneyTests(SignatureCase):
    def test_tc_e2e_7201_create_draw_fail_unsigned_then_confirm_and_show(self):
        """US382 / AC-382-01,02,03,06：发起→未签拒绝→确认→业务生效。"""
        flow = self.flow()
        created = self.request("post", "/resolutions", {"title": "签字完整旅程", "content": "已核对正文",
                                "approval_flow_id": flow.id}, self.chair_token)
        self.assert_ok(created, 201)
        instance = ApprovalInstance.objects.get(subject_type="resolution", subject_id=created.data["id"])
        tasks = self.request("get", "/approval/tasks", token=self.a_token)
        self.assertIn(instance.id, [r["instance_id"] for r in tasks.data["results"]])
        self.assert_error(self.request("post", f"/approval/instances/{instance.id}/decision", {"action": "APPROVE"}, self.a_token), 400)
        self.assert_ok(self.signed(instance, comment="本人已核对"))
        detail = self.request("get", f"/resolutions/{created.data['id']}", token=self.chair_token)
        self.assertEqual(detail.data["status"], "APPROVED")
        actions = self.request("get", f"/approval/instances/{instance.id}", token=self.chair_token).data["actions"]
        self.assertEqual(actions[-1]["signature"], DRAWING)
        self.assertEqual(actions[-1]["comment"], "本人已核对")

    def test_tc_e2e_7202_two_clients_reread_all_signed_actions_and_forbidden_outsider(self):
        """US383 / AC-383-01～04：两个独立认证客户端读相同持久字迹。"""
        _, instance = self.resolution([("ALL", [self.a, self.b])])
        self.assert_ok(self.signed(instance))
        alternate = copy.deepcopy(DRAWING); alternate["strokes"] = [[[10, 10], [50, 90], [70, 50]]]
        self.assert_ok(self.signed(instance, self.b_token, drawing=alternate))
        first = self.request("get", f"/approval/instances/{instance.id}", token=self.a_token).data
        second = self.request("get", f"/approval/instances/{instance.id}", token=self.b_token).data
        self.assertEqual(first["actions"], second["actions"])
        self.assertEqual([a["signature"] for a in first["actions"] if a["signature"]], [DRAWING, alternate])
        self.assert_error(self.request("get", f"/approval/instances/{instance.id}", token=self.out_token), 403)

    def test_tc_e2e_7203_save_reuse_replace_delete_old_document_keeps_signature(self):
        """US384 / AC-384-01～05：个人模板完整生命周期。"""
        saved = self.template(); version = saved.data["version"]
        _, instance = self.resolution()
        self.assert_ok(self.signed(instance, drawing=None, template_version=version))
        changed = copy.deepcopy(DRAWING); changed["strokes"] = [[[100, 30], [300, 180]]]
        updated = self.template(drawing=changed, expected=version); self.assert_ok(updated)
        self.assert_ok(self.request("delete", "/approval/signature-template", {"expected_version": updated.data["version"]}, self.a_token), 204)
        self.assertIsNone(self.request("get", "/approval/signature-template", token=self.a_token).data["drawing"])
        old = build_approval_document(instance.id, self.chair)
        self.assertEqual(old["actions"][-1]["signature"], DRAWING)
        response = self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.chair_token)
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))

    def test_tc_e2e_7204_same_person_multiple_steps_and_all_require_separate_actions(self):
        """US385 / AC-385-01～05：逐步独立确认、会签齐备才通过。"""
        _, instance = self.resolution([("ANY", [self.a]), ("ALL", [self.a, self.b])])
        self.assertEqual(self.signed(instance).data["current_step_order"], 2)
        self.assert_error(self.signed(instance, step_order=1), 409)
        second = self.signed(instance); self.assertEqual(second.data["status"], "PENDING")
        self.assertEqual(self.signed(instance, self.b_token).data["status"], "APPROVED")
        self.assertEqual(list(instance.actions.filter(action="APPROVE").order_by("id").values_list("actor_id", "step_order")),
                         [(self.a.id, 1), (self.a.id, 2), (self.b.id, 2)])

    def test_tc_e2e_7205_partial_sign_withdraw_download_labels_actual_round(self):
        """US386 / AC-386-01～04：在办签字→下载→撤回仍可下载同轮。"""
        row, instance = self.resolution([("ANY", [self.a]), ("ANY", [self.b])])
        self.assert_ok(self.signed(instance))
        doc = build_approval_document(instance.id, self.chair)
        self.assertEqual(doc["status"], "PENDING")
        self.assertEqual(sum(bool(a["signature"]) for a in doc["actions"]), 1)
        self.assert_ok(self.request("post", f"/resolutions/{row.id}/withdraw", token=self.chair_token))
        doc = build_approval_document(instance.id, self.chair)
        self.assertEqual(doc["status"], "WITHDRAWN")
        response = self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.admin_token)
        self.assert_ok(response)
        self.assertIn(f"r{doc['revision']}", response["Content-Disposition"])
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))

    def test_tc_e2e_7206_real_chinese_long_document_and_signature_pdf_for_print_qa(self):
        """US387 / AC-387-01～03：真实业务长文、多附件与实际PDF；真打印manual。"""
        row, instance = self.resolution(title="签字审批单中文分页验收", content=("这是一段用于验证中文换行和连续分页的虚构正文。" * 180) + "END-OF-CONTENT")
        for i in range(2):
            Attachment.objects.create(owner_type="MEMBER", owner_id=self.chair.id, purpose="RESOLUTION",
                original_name=f"测试附件-{i}.pdf", content_type="application/pdf", size=100 + i,
                sha256="0" * 64, storage_path=f"test-qa-{i}", status="LINKED", linked_type="resolution", linked_id=str(row.id))
        self.assert_ok(self.signed(instance, comment="核对全部正文与附件清单后签字"))
        document = build_approval_document(instance.id, self.chair)
        self.assertTrue(dict(document["fields"])["正文"].endswith("END-OF-CONTENT"))
        self.assertEqual(len(document["attachments"]), 2)
        response = self.request("get", f"/approval/instances/{instance.id}/pdf", token=self.chair_token)
        self.assert_ok(response)
        pdf = b"".join(response.streaming_content)
        self.assertTrue(pdf.startswith(b"%PDF") and pdf.rstrip().endswith(b"%%EOF"))
        target = os.environ.get("OCAP_SIGNATURE_PDF_QA_DIR")
        if target:
            path = Path(target); path.mkdir(parents=True, exist_ok=True)
            (path / "signature-business-qa.pdf").write_bytes(pdf)
        # 另走真实收入主体，验证跨页明细不只覆盖长正文。
        from apps.income.models import IncomeSheet, IncomeRecord
        from apps.ledger.models import LedgerAccount
        account = LedgerAccount.objects.create(name="虚构分页验收账户")
        sheet = IncomeSheet.objects.create(title="十二行收入明细分页验收", status="PENDING",
                                          submitted_by=self.chair, account=account, total_amount=120)
        for line in range(1, 13):
            IncomeRecord.objects.create(sheet=sheet, line_no=line, occurred_on="2026-01-02", amount=10,
                category="利息", source_note=f"第{line}行来源", remark=("完整明细备注" * 12) + f"END-ROW-{line}")
        flow = self.flow(scope="INCOME")
        income_instance = ApprovalEngine.submit(scope="INCOME", subject_type="income_sheet", subject_id=sheet.id,
                                                flow_id=flow.id, submitter=self.chair)
        self.assert_ok(self.signed(income_instance))
        document = build_approval_document(income_instance.id, self.chair)
        self.assertEqual(len(document["details"]), 12)
        self.assertTrue(dict(document["details"][-1])["备注"].endswith("END-ROW-12"))
        response = self.request("get", f"/approval/instances/{income_instance.id}/pdf", token=self.chair_token)
        self.assert_ok(response)
        income_pdf = b"".join(response.streaming_content)
        self.assertTrue(income_pdf.startswith(b"%PDF"))
        if target: (Path(target) / "signature-income-qa.pdf").write_bytes(income_pdf)

    def test_tc_e2e_7207_old_unsigned_action_remains_old_new_pending_action_must_sign(self):
        """US388 / AC-388-01,02：旧在办会签动作不倒填。"""
        _, instance = self.resolution([("ALL", [self.a, self.b])])
        step = instance.step_states.get(step_order=1)
        legacy = ApprovalAction.objects.create(instance=instance, actor=self.a, action="APPROVE", step_state=step, step_order=1)
        original_time = legacy.acted_at
        self.template()
        self.assert_error(self.request("post", f"/approval/instances/{instance.id}/decision", {"action": "APPROVE"}, self.b_token), 400)
        self.assert_ok(self.signed(instance, self.b_token))
        timeline = self.request("get", f"/approval/instances/{instance.id}", token=self.chair_token).data
        old = next(a for a in timeline["actions"] if a["id"] == legacy.id)
        self.assertEqual(old["signature_status"], "LEGACY_UNSIGNED")
        self.assertIsNone(old["signature"])
        self.assertEqual(old["acted_at"], original_time)
        self.assertEqual(timeline["actions"][-1]["signature_status"], "SIGNED")
