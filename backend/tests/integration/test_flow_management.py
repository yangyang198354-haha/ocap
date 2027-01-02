from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone

from apps.approval.models import ApprovalFlow, ApprovalStep, StepApprover
from apps.committee.models import Seat
from tests.integration.test_approval_flow_steps import ApprovalStepsBase


class FlowManagementTests(ApprovalStepsBase):
    path = "/admin/approval/flows"

    def listing(self, **params):
        return self.assert_ok(self.api("get", self.path, params, token=self.admin_token)).json()

    def test_filter_counts_usage_and_legacy_review(self):
        first = self.make_steps_flow([
            {"name": "材料初审", "approver_ids": [self.a1.id, self.a2.id]},
            {"name": "联合核验", "strategy": "ALL", "approver_ids": [self.a1.id]},
        ])
        rid = self.submit(first)
        old = self.make_flow(name="旧流程", approvers=[self.a2])
        ApprovalFlow.objects.filter(pk=old.pk).update(is_active=False)
        self.make_flow(mode="HALF_MAJORITY")
        data = self.listing(page_size=1)
        self.assertEqual(data["counts"], {"all": 3, "active": 2, "inactive": 1, "review": 0})
        self.assertEqual(data["results"][0]["usage_count"], 1)
        self.assertEqual(data["results"][0]["pending_count"], 1)
        self.assertEqual(self.listing(q="业主甲")["count"], 2)
        self.assertEqual(self.listing(q=self.a1.phone)["count"], 1)
        self.assertEqual(self.listing(q=self.a2.account_no)["count"], 2)
        self.assertEqual(self.listing(q="联合核验", scope="RESOLUTION", mode="DESIGNATED")["count"], 1)
        self.assertEqual(self.listing(bucket="inactive")["results"][0]["id"], old.id)
        self.assertEqual(self.listing(q="旧流程", bucket="active")["counts"]["inactive"], 1)
        self.assertEqual(self.instance_of(rid).flow_snapshot["steps"][1]["strategy"], "ALL")
        Seat.objects.filter(user=self.a2).update(term_end=timezone.localdate() - timedelta(days=1))
        check = self.listing(bucket="review")
        self.assertEqual(check["count"], 2)
        self.assertFalse(check["results"][1]["approvers"][0]["eligible"])
        self.assert_error(self.api("put", f"{self.path}/{old.id}", {"is_active": True},
                                   token=self.admin_token), 422, "APPROVER_NOT_COMMITTEE_MEMBER")
        self.assert_error(self.api("get", self.path, {"bucket": "bad"}, token=self.admin_token), 400)

    def test_admin_only_contacts_and_voting(self):
        self.make_seat(self.make_user()[0], "REPRESENTATIVE")
        Seat.objects.filter(user=self.a3).update(term_start=timezone.localdate() + timedelta(days=1))
        flow = self.make_steps_flow([{"name": "初审", "approver_ids": [self.a1.id]}])
        self.make_flow(mode="HALF_MAJORITY")
        data = self.listing()
        self.assertEqual({p["id"] for p in data["members"]}, {self.chair.id, self.a1.id, self.a2.id})
        self.assertEqual(data["voting"]["need_agree"], 2)
        self.assertEqual(data["results"][0]["steps"][0]["approvers"][0]["phone"], self.a1.phone)
        self.assert_error(self.api("get", self.path, token=self.t1), 403)
        public = self.api("get", "/approval/flows?scope=RESOLUTION", token=self.t1).json()
        self.assertNotIn("phone", public[0]["steps"][0]["approvers"][0])
        Seat.objects.filter(user__in=[self.a1, self.a2]).update(user=None)
        data = self.listing(bucket="review")
        self.assertEqual(data["voting"]["denominator"], 3)
        self.assertFalse(data["voting"]["can_pass"])
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["results"][0]["id"], flow.id)

    def test_version_and_atomic_steps(self):
        flow = self.make_steps_flow([{"name": "初审", "approver_ids": [self.a1.id]}])
        url = f"{self.path}/{flow.id}"
        version = self.listing()["results"][0]["version"]
        payload = {"expected_version": version, "name": "新名称",
                   "steps": [{"name": "终审", "approver_ids": [self.a2.id]}]}
        with patch.object(StepApprover.objects, "bulk_create", side_effect=RuntimeError("interrupted")):
            with self.assertRaises(RuntimeError):
                self.api("put", url, payload, token=self.admin_token)
        self.assertEqual(ApprovalStep.objects.get(flow=flow).name, "初审")
        self.assert_ok(self.api("put", url, payload, token=self.admin_token))
        for method in ("put", "delete"):
            self.assert_error(self.api(method, url, payload, token=self.admin_token), 409, "FLOW_CHANGED")
        self.assertEqual(ApprovalStep.objects.get(flow=flow).name, "终审")
        for bad in [{"name": "  "}, {"scope": "OTHER"}, {"mode": "ALL"}, {"is_active": "false"}]:
            self.assert_error(self.api("put", url, bad, token=self.admin_token), 400)
        self.assertEqual(self.listing()["results"][0]["name"], "新名称")

    def test_empty_steps_and_switching_vote_mode(self):
        empty = ApprovalFlow.objects.create(name="旧空流程", scope="EXPENSE")
        flow = self.make_flow(mode="HALF_MAJORITY")
        self.assertEqual(self.listing(bucket="review")["results"][0]["id"], empty.id)
        self.assert_error(self.api("put", f"{self.path}/{flow.id}", {"mode": "DESIGNATED"},
                                   token=self.admin_token), 422, "INVALID_STEPS")
        for invalid in [[], [None], [True], ["not a number"]]:
            self.assert_error(self.api("post", self.path, {
                "scope": "EXPENSE", "name": "费用", "steps": [{"name": "核验", "approver_ids": invalid}],
            }, token=self.admin_token), 422)

    def test_unbound_seats_and_lost_eligibility_before_save(self):
        flow = self.make_flow(approvers=[self.a1])
        data = self.listing()
        Seat.objects.all().update(user=None)
        result = self.listing(bucket="review")
        self.assertEqual(result["members"], [])
        self.assertEqual(result["count"], 1)
        url = f"{self.path}/{flow.id}"
        self.assert_error(self.api("put", url, {"expected_version":data["results"][0]["version"],
                                                "approver_ids":[self.a1.id]}, token=self.admin_token),
                          422, "APPROVER_NOT_COMMITTEE_MEMBER")
        self.assert_ok(self.api("put", url, {"is_active":False}, token=self.admin_token))
        self.assertFalse(self.listing()["results"][0]["is_active"])
