from datetime import timedelta

from django.utils import timezone

from apps.committee.models import CommitteeConfig, Seat
from apps.committee.services import add_months
from tests.batch1118_support import SeatHolderBase


class SeatManagementTests(SeatHolderBase):
    path = "/admin/committee/seats"

    def listing(self, **params):
        return self.assert_ok(self.api("get", self.path, params, token=self.admin_token)).json()

    def preview(self, **params):
        return self.assert_ok(self.api("post", self.path + "/preview", params, token=self.admin_token)).json()

    def test_independent_scopes_and_voting(self):
        today = timezone.localdate()
        for n, role in enumerate(["MEMBER", "VICE_CHAIR", "REPRESENTATIVE", "MEMBER"]):
            _, owner, _, _ = self.reg_unit(name=f"任职{n}", room=str(301 + n))
            row = self.pending_seat(owner, role)
            if n == 0:
                row.term_end = today + timedelta(days=30)
            if n == 1:
                row.bind_conflict_at = timezone.now()
            if n == 3:
                row.term_start = today + timedelta(days=1)
            row.save()
        data = self.listing(page_size=1)
        self.assertEqual(data["counts"], dict(active=4, pending=3, conflict=1, voting=2,
                                              future=1, expiring=1, ended=0))
        self.assertEqual(self.listing(scope="voting")["count"], 2)
        self.assertEqual(self.listing(term="future", binding="PENDING_BIND")["count"], 1)
        self.assertEqual(self.listing(q="任职", scope="expiring")["count"], 1)
        self.assertEqual(self.listing(q="任职", position="REPRESENTATIVE")["counts"]["voting"], 0)
        config = self.api("get", "/admin/committee/config", token=self.admin_token).json()
        self.assertEqual(config["occupied"]["MEMBER"], 2)
        self.assertEqual(config["half_majority_hint"]["pending_bind"], 2)
        self.assertEqual(config["half_majority_hint"]["need_agree"], 2)
        self.assertFalse(config["half_majority_hint"]["can_pass"])
        self.assert_error(self.api("get", self.path, {"scope": "bogus"}, token=self.admin_token), 400, "INVALID_QUERY")

    def test_filtered_history_pages_include_phone_and_actual_end(self):
        unit, owner, phones, _ = self.reg_unit(name="历史甲")
        today = timezone.localdate()
        Seat.objects.bulk_create([
            Seat(holder_owner=owner, holder_name=owner.name, holder_unit_text=unit.specific_part,
                 status="REVOKED", end_reason="REVOKED", ended_at=timezone.now(),
                 active_slot=None, term_start=today, term_end=today + timedelta(days=55), position="MEMBER")
            for _ in range(53)
        ])
        self.assertEqual(self.listing(name="历史甲")["ended_count"], 53)
        self.assertEqual(self.listing(q="查无此人")["ended_count"], 0)
        for term in (phones[0], unit.specific_part, owner.name):
            data = self.listing(bucket="ended", q=term, page_size=50, page=2)
            self.assertEqual(len(data["results"]), 3)
            self.assertEqual(data["results"][0]["holder_detail"]["phone"], phones[0])
            self.assertTrue(data["results"][0]["ended_at"])

    def test_preview_creation_revalidation_and_future_change(self):
        unit, owner, phones, _ = self.reg_unit()
        self.make_owner(phone=phones[0], unit=unit)
        start = timezone.localdate() + timedelta(days=7)
        body = dict(registry_owner_id=owner.id, position="MEMBER", term_start=str(start))
        self.assertEqual(self.api("post", self.path + "/preview", body).status_code, 401)
        plan = self.preview(**body)
        self.assertEqual(plan["bind_state"], "BOUND")
        self.assertFalse(Seat.objects.exists())
        self.assertFalse(self.actions("SEAT_GRANTED").exists())
        CommitteeConfig.objects.update(term_months_member=24)
        body["expected"] = plan
        self.assert_error(self.api("post", self.path, body, token=self.admin_token), 409, "SEAT_CHANGED")
        self.assertFalse(Seat.objects.exists())
        body["expected"] = self.preview(**body)
        row = self.assert_ok(self.api("post", self.path, body, token=self.admin_token), 201).json()
        plan = self.preview(seat_id=row["id"], position="CHAIR")
        self.assertEqual(plan["previous_occupied"], 1)
        self.assertEqual(plan["term_start"], str(start))
        self.assertEqual(plan["term_end"], str(add_months(start, 12)))
        path = self.path + "/" + str(row["id"])
        data = {"position": "CHAIR", "expected": plan}
        new = self.assert_ok(self.api("patch", path, data, token=self.admin_token)).json()
        self.assertFalse(new["effective"])
        self.assertEqual(self.listing(bucket="ended")["results"][0]["end_reason"], "CHANGED")
        self.assert_error(self.api("patch", path, data, token=self.admin_token), 409, "ALREADY_ENDED")

    def test_stale_revoke_and_changed_capacity(self):
        _, owner, _, _ = self.reg_unit()
        seat = self.pending_seat(owner)
        path = self.path + "/" + str(seat.pk)
        expected = {"position": "MEMBER", "bound_id": 999}
        self.assert_error(self.api("delete", path, {"expected": expected}, token=self.admin_token), 409, "SEAT_CHANGED")
        plan = self.preview(seat_id=seat.pk, position="CHAIR")
        user, _ = self.make_user()
        self.make_seat(user, "CHAIR")
        self.assert_error(self.api("patch", path, {"position": "CHAIR", "expected": plan},
                                   token=self.admin_token), 409, "SEAT_CHANGED")
        self.assertEqual(self.listing(position="MEMBER")["count"], 1)
        expected["bound_id"] = None
        self.assertEqual(self.api("delete", path, {"expected": expected}, token=self.admin_token).status_code, 204)
        self.assertTrue(self.actions("SEAT_REVOKED").exists())
