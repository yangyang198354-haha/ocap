from datetime import timedelta
from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.db.migrations.exceptions import IrreversibleError
from django.utils import timezone

from apps.polls.models import Poll, PollResponse, Question
from apps.residency.models import Membership
from tests.support import ApiTestBase


class SurveyUnitTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.head, self.token, self.unit = self.make_owner()
        self.owner, self.other, _ = self.make_owner(unit=self.unit, role="OWNER")
        self.resident, self.live = self.make_resident(self.unit)
        _, self.neighbor, self.foreign = self.make_owner()
        self.poll = Poll.objects.create(creator=self.head, title="停车", survey_scope="OWNERS_ONLY",
                                        deadline=timezone.now() + timedelta(days=1))
        question = Question.objects.create(poll=self.poll, title="建议", qtype="TEXT")
        self.url = f"/polls/{self.poll.pk}"
        self.answers = [{"question_id": question.pk, "value": "增加车位"}]

    def post(self, token, **extra):
        return self.api("post", self.url + "/responses", {"answers": self.answers, **extra}, token=token)

    def detail(self, token):
        return self.api("get", self.url, token=token).json()

    def test_owner_only_and_visibility(self):
        self.assert_error(self.post(self.live), 403, "FORBIDDEN")
        self.assert_ok(self.post(self.token), 201)
        self.assert_error(self.post(self.other), 409, "ALREADY_VOTED")
        self.assertEqual(self.detail(self.live)["units"], [])
        self.assertFalse(self.detail(self.neighbor)["units"][0]["responded"])
        self.assertNotIn("response", self.detail(self.neighbor)["units"][0])
        self.assertNotIn("results", self.detail(self.other))
        self.assertFalse(self.detail(self.other)["can_respond"])
        for status in ("OPEN", "CLOSED"):
            Poll.objects.filter(pk=self.poll.pk).update(status=status)
            self.assertNotIn("response", self.detail(self.other)["units"][0])
            response = self.detail(self.token)["units"][0]["response"]
            self.assertEqual(response["answers"], self.answers)
            self.assertEqual(response["submitted_by"], self.head.maple_id)
        self.owner.memberships.update(ended_at=timezone.now())
        self.assertEqual(self.detail(self.other)["units"], [])

    def test_resident_submission_blocks_entire_unit(self):
        self.poll.survey_scope = "OWNERS_AND_RESIDENTS"
        self.poll.save()
        self.resident.nickname = "小林"
        self.resident.save()
        _, roommate = self.make_resident(self.unit)
        before = self.api("get", "/me?sync=1", token=self.other).json()["sync"]["polls"]
        self.assert_ok(self.post(self.live, unit_id=self.unit.pk), 201)
        after = self.api("get", "/me?sync=1", token=self.other).json()["sync"]["polls"]
        self.assertNotEqual(before, after)
        self.assertEqual(self.detail(self.live)["my_response"], self.answers)
        for token in (self.token, self.other, roommate):
            self.assert_error(self.post(token), 409, "ALREADY_VOTED")
            home = self.api("get", "/polls?home=1", token=token).json()["results"][0]
            self.assertTrue(home["responded"])
            page = self.api("get", "/polls?mobile=1", token=token).json()
            self.assertEqual(page["pending_count"], 0)
            self.assertFalse(page["results"][0]["can_respond"])
            self.assertNotIn("小林", str(page))
        self.assertNotIn("response", self.detail(roommate)["units"][0])
        self.assertNotIn("my_response", self.detail(roommate))
        self.assertNotIn("response", self.detail(self.token)["units"][0])
        response = self.detail(self.live)["units"][0]["response"]
        self.assertIn("小林", response["submitted_by"])
        self.assertEqual(response["answers"], self.answers)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PollResponse.objects.create(poll=self.poll, user=self.owner, unit=self.unit, account_slot=None)

    def test_owner_elsewhere_cannot_read_as_resident_here(self):
        self.poll.survey_scope = "OWNERS_AND_RESIDENTS"
        self.poll.save()
        Membership.objects.create(user=self.resident, unit=self.foreign, role="OWNER", source="REGISTRY")
        self.assert_ok(self.post(self.other), 201)
        self.assert_ok(self.post(self.neighbor), 201)
        units = {u["unit_id"]: u for u in self.detail(self.live)["units"]}
        self.assertNotIn("response", units[self.unit.pk])
        self.assertNotIn("response", units[self.foreign.pk])

    def test_multi_unit_access_pending_and_counts(self):
        second = self.make_unit()
        Membership.objects.create(user=self.head, unit=second, role="OWNER", source="REGISTRY")
        Membership.objects.create(user=self.head, unit=self.foreign, role="RESIDENT", source="APPLICATION")
        self.assert_error(self.post(self.token), 400, "INVALID_VALUE")
        self.assert_error(self.post(self.token, unit_id=self.foreign.pk), 403, "FORBIDDEN")
        self.assert_ok(self.post(self.token, unit_id=self.unit.pk), 201)
        self.assertTrue(self.detail(self.token)["can_respond"])
        self.assertFalse(self.api("get", "/polls?home=1", token=self.token).json()["results"][0]["responded"])
        page = self.api("get", "/polls?mobile=1", token=self.token).json()
        self.assertEqual(page["pending_count"], 1)
        self.assertTrue(page["results"][0]["can_respond"])
        self.assert_ok(self.post(self.token, unit_id=second.pk), 201)
        self.assertFalse(self.detail(self.token)["can_respond"])
        Poll.objects.filter(pk=self.poll.pk).update(deadline=timezone.now() - timedelta(seconds=1))
        result = self.detail(self.token)["results"]
        self.assertEqual((result["responses"], result["participants"], result["questions"][0]["count"]),
                         (2, 2, 2))

    def test_backfill_first_unambiguous_submission_only(self):
        Membership.objects.create(user=self.owner, unit=self.foreign, role="OWNER", source="REGISTRY")
        self.poll.survey_scope = "OWNERS_AND_RESIDENTS"
        self.poll.save()
        for user in (self.owner, self.resident, self.head):
            PollResponse.objects.create(poll=self.poll, user=user)
        migration = import_module("apps.polls.migrations.0004_survey_unit")
        schema = SimpleNamespace(connection=connection)
        migration.guard_rollback(apps, schema)
        migration.backfill_units(apps, schema)
        with self.assertRaises(IrreversibleError):
            migration.guard_rollback(apps, schema)
        self.assertEqual(self.poll.responses.count(), 3)
        self.assertEqual(self.poll.responses.get(unit=self.unit).user_id, self.resident.pk)
        self.assertEqual(self.poll.responses.filter(unit=None).count(), 2)
