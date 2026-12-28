import tempfile
from contextlib import closing
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.polls.models import Poll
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
        self.assert_error(self.api("get", url + "/participants", token=self.token), 409, "NOT_CLOSED")
        Poll.objects.filter(pk=data["id"]).update(deadline=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.api("get", url + "/participants").status_code, 401)
        return url + "/participants"

    def test_survey_roster_only_unit_fields(self):
        _, token = self.make_resident(self.unit)
        url = self.answer_and_close("SURVEY", token)
        data = self.api("get", url, token=self.guest).json()
        self.assertEqual(data, {"kind": "SURVEY", "count": 1, "results": [
            {"building": self.unit.building, "specific_part": self.unit.specific_part}]})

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
