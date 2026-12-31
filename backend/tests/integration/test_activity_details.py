import tempfile
from contextlib import closing
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.polls.models import Poll, PollResponse
from apps.resolutions.models import Resolution, Vote
from tests.support import ApiTestBase


class ActivityDetailsTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.chair, self.token, self.unit = self.make_owner()
        self.make_seat(self.chair, "CHAIR")
        self.rep, self.rep_token, self.rep_unit = self.make_owner()
        self.make_seat(self.rep, "REPRESENTATIVE")
        self.rep.nickname = "听竹"
        self.rep.save()
        _, self.guest = self.make_user()

    def create(self, kind="SURVEY", **extra):
        return self.api("post", "/polls", {
            "kind": kind, "survey_scope": "OWNERS_AND_RESIDENTS", "title": "照明改造",
            "description": "拟更换步道路灯", "deadline": (timezone.now()+timedelta(days=2)).isoformat(),
            "questions": [{"title": "意见", "qtype": "TEXT"}], **extra,
        }, token=self.token)

    def answer_and_close(self, kind, token):
        data = self.assert_ok(self.create(kind), 201).data
        url = f"/polls/{data['id']}"
        self.assert_ok(self.api("post", url + "/responses", {"answers": [
            {"question_id": data["questions"][0]["id"], "value": "私人意见"}]}, token=token), 201)
        live = self.assert_ok(self.api("get", url + "/participants", token=self.token)).json()
        self.assertEqual(live["count"], 1)
        self.assertEqual(set(live["results"][0]), {"user_id", "display_name", "avatar_url", "voted_at"})
        self.assert_error(self.api("get", url + "/result", token=self.token), 409, "NOT_CLOSED")
        Poll.objects.filter(pk=data["id"]).update(deadline=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.api("get", url + "/participants").status_code, 401)
        return url + "/participants"

    def test_survey_roster_first_participation_only(self):
        resident, token = self.make_resident(self.unit)
        url = self.answer_and_close("SURVEY", token)
        poll = Poll.objects.get(kind="SURVEY")
        for user, unit in [(self.rep, self.rep_unit), (resident, self.make_unit())]:
            PollResponse.objects.create(poll=poll, user=user, unit=unit, account_slot=None)
        data = self.api("get", url, token=self.guest).json()
        self.assertEqual(data["count"], 2)
        self.assertEqual([r["user_id"] for r in data["results"]], [resident.pk, self.rep.pk])
        for row in data["results"]:
            self.assertEqual(set(row), {"user_id", "display_name", "avatar_url", "voted_at"})

    def test_both_rosters_respect_profile_visibility(self):
        self.make_seat(self.make_owner()[0], "REPRESENTATIVE")
        url = self.answer_and_close("REP_VOTE", self.rep_token)
        res = Resolution.objects.create(title="决议", initiator=self.chair, approval_mode="HALF_MAJORITY",
                                        status="APPROVED")
        Vote.objects.create(resolution=res, voter=self.rep, choice="AGREE")
        for path in (url, f"/resolutions/{res.pk}/participants"):
            for visible in (False, True, False):
                self.rep.real_name_visible = visible
                self.rep.save()
                body = self.api("get", path, token=self.guest).json()
                self.assertEqual(body["count"], 1)
                row = body["results"][0]
                self.assertEqual(row["display_name"], "听竹")
                self.assertEqual(row.get("real_name"), "业主甲" if visible else None)
                self.assertEqual(set(row)-{"real_name"}, {"user_id", "display_name", "avatar_url", "voted_at"})

    def test_paged_rosters_keep_total_order_and_privacy(self):
        rep_url = self.answer_and_close("REP_VOTE", self.rep_token)
        PollResponse.objects.create(poll=Poll.objects.get(kind="REP_VOTE"), user=self.chair)
        res = Resolution.objects.create(title="决议", initiator=self.chair, approval_mode="HALF_MAJORITY",
                                        status="APPROVED")
        for voter in (self.rep, self.chair):
            Vote.objects.create(resolution=res, voter=voter, choice="AGREE")
        survey_url = self.answer_and_close("SURVEY", self.token)
        self.rep_unit.building = "10"
        self.rep_unit.save()
        PollResponse.objects.create(poll=Poll.objects.get(kind="SURVEY"), user=self.rep,
                                    unit=self.rep_unit, account_slot=None)
        for url in (rep_url, f"/resolutions/{res.pk}/participants", survey_url):
            all_rows = self.api("get", url, token=self.guest).json()["results"]
            for page in (1, 2, 3):
                data = self.api("get", url, {"page": page, "page_size": 1}, token=self.guest).json()
                self.assertEqual((data["count"], data["page"], data["page_size"]), (2, page, 1))
                self.assertEqual(data["results"], all_rows[page-1:page])
                self.assertNotIn("buildings", data)
        unfiltered = self.api("get", survey_url, {"page_size": 1, "building": "10"}, token=self.guest).json()
        self.assertEqual(unfiltered["count"], 2)
        self.assertEqual(unfiltered["results"][0]["user_id"], self.chair.pk)

    def test_materials_and_ownership(self):
        with tempfile.TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            for kind in ("SURVEY", "REP_VOTE"):
                file = SimpleUploadedFile("预算.pdf", b"%PDF-1.4 example", content_type="application/pdf")
                fid = self.assert_ok(self.upload("/attachments", {"purpose": "POLL", "file": file},
                                                 token=self.token), 201).data["id"]
                download = f"/attachments/{fid}/download"
                self.assertEqual(self.api("get", download, token=self.guest).status_code, 404)
                data = self.assert_ok(self.create(kind, attachment_ids=[fid]), 201).data
                self.assert_error(self.create(kind, attachment_ids=[fid]), 400, "ATTACHMENT_LIMIT")
                details = self.api("get", f"/polls/{data['id']}", token=self.guest).json()
                self.assertEqual(details["creator_name"], self.chair.identity_label)
                self.assertEqual(details["attachments"][0]["id"], fid)
                with closing(self.api("get", download, token=self.guest)) as response:
                    self.assertEqual(response.status_code, 200)
