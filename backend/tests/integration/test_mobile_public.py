from datetime import timedelta

from django.utils import timezone

from apps.core.config import SystemConfig
from apps.ledger.models import LedgerAccount, LedgerEntry
from apps.polls.models import Poll, PollResponse, Question
from tests.batch1118_support import SeatHolderBase


class MobilePublicTests(SeatHolderBase):
    def test_active_entries_month_and_privacy(self):
        _, token = self.make_user()
        today = timezone.localdate()
        enabled = LedgerAccount.objects.create(name="公区")
        disabled = LedgerAccount.objects.create(name="停用", status="DISABLED")
        for i, (a, direction, state) in enumerate([
            (enabled, "INCOME", "ACTIVE"), (enabled, "EXPENSE", "ACTIVE"),
            (enabled, "EXPENSE", "VOIDED"), (disabled, "INCOME", "ACTIVE")
        ]):
            LedgerEntry.objects.create(account=a, direction=direction, amount=10+i, status=state,
                                       summary="事由", occurred_on=today, source_type="demo", source_id=i+1)
        params = {"status": "ENABLED", "monthly": 1}
        data = self.assert_ok(self.api("get", "/ledger/accounts/summary", params, token=token)).json()
        row = next(a for a in data["accounts"] if a["id"] == enabled.id)
        self.assertEqual((row["month_income"], row["month_expense"]), ("10.00", "11.00"))
        SystemConfig.set("report.show_expense_reason", False, None)
        params = {"dashboard": 1, "account_id": enabled.id}
        dashboard = self.assert_ok(self.api("get", "/ledger/entries", params, token=token)).json()
        self.assertEqual(dashboard["months"][-1]["closing_balance"], "-1.00")
        self.assertNotIn("detail", dashboard)
        params.update(quarter=(today.month-1)//3+1, detail=1)
        book = self.assert_ok(self.api("get", "/ledger/entries", params, token=token)).json()
        self.assertEqual((book["total_income"], book["total_expense"]), ("10.00", "11.00"))
        self.assertEqual(len(book["detail"]), 2)
        self.assertIsNone(book["detail"][1]["summary"])
        self.assertNotIn("source_id", book["detail"][1])
        self.assertEqual(self.api("get", "/ledger/entries", dict(params, quarter=5), token=token).status_code, 400)
        page = self.assert_ok(self.api("get", "/ledger/entries", {
            "month": today.strftime("%Y-%m"), "page_size": 1}, token=token)).json()
        self.assertEqual((page["count"], page["net"]), (2, "-1.00"))
        self.assertIsNone(page["results"][0]["summary"])
        self.assertNotIn("source_id", page["results"][0])
        income = self.assert_ok(self.api("get", "/ledger/entries", {
            "direction": "INCOME", "account_id": enabled.id}, token=token)).json()
        self.assertEqual((income["count"], income["net"], income["results"][0]["summary"]), (1, "10.00", "事由"))
        for params in ({"direction": "INVALID"}, {"account_id": "-1"}):
            self.assertEqual(self.api("get", "/ledger/entries", params, token=token).status_code, 400)
        self.assertIn(self.api("get", "/ledger/entries").status_code, (401, 403))
        self.assertEqual(self.api("get", "/ledger/entries", {"month": "2026-13"}, token=token).status_code, 400)
        self.assertEqual(self.api("get", "/ledger/entries", {"account_id": disabled.id}, token=token).json()["count"], 0)

    def test_mobile_poll_personal_state_precedes_pagination(self):
        user, token, unit = self.make_owner()
        _, guest = self.make_user()
        for i in range(2):
            p = Poll.objects.create(creator=user, kind="SURVEY", survey_scope="OWNERS_ONLY",
                                    title="调查", deadline=timezone.now()+timedelta(days=i+1))
            Question.objects.create(poll=p, title="是否同意", qtype="AGREE_OPPOSE_ABSTAIN")
            if i == 0:
                PollResponse.objects.create(poll=p, user=user, unit=unit, account_slot=None)
        params = {"mobile": 1, "status": "OPEN", "page_size": 1}
        page = self.assert_ok(self.api("get", "/polls", params, token=token)).json()
        self.assertEqual(page["pending_count"], 1)
        self.assertEqual(page["results"][0]["id"], p.id)
        self.assertNotIn("results", page["results"][0])
        second = self.api("get", "/polls", dict(params, page=2), token=token).json()["results"][0]
        self.assertTrue(second["responded"])
        mine = self.api("get", "/polls", dict(params, responded=1), token=token).json()
        self.assertEqual((mine["count"], mine["results"][0]["id"]), (1, second["id"]))
        self.assertFalse(second["can_respond"])
        self.assertFalse(self.api("get", "/polls", params, token=guest).json()["results"][0]["can_respond"])
