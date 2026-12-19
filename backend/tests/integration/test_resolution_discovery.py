from datetime import timedelta

from django.utils import timezone

from apps.polls.models import Poll
from apps.resolutions.models import Resolution
from tests.integration.test_batch1118_resolutions import ResBase


class DiscoveryTests(ResBase):
    def feed(self, token=None, **params):
        return self.assert_ok(self.api("get", "/resolutions", {"discovery": 1, **params},
                                       token=token or self.itoken)).json()

    def detail(self, r, token):
        return self.assert_ok(self.api("get", f"/resolutions/{r.pk}", {"discovery": 1}, token=token)).json()

    def test_mixed_sources_sorted_before_pagination(self):
        _, guest = self.make_user()
        live = self.make_res()
        self.make_res(mode="DESIGNATED")
        self.make_res(status="WITHDRAWN")
        end = self.make_res(status="APPROVED")
        end.decided_at = timezone.now() - timedelta(days=8)
        end.save()
        for kind, state in [("SURVEY", "CLOSED"), ("REP_VOTE", "OPEN"), ("REP_VOTE", "CLOSED")]:
            Poll.objects.create(id=end.id if kind == "REP_VOTE" and state == "CLOSED" else end.id + (1 if kind == "SURVEY" else 2),
                                creator=self.initiator, kind=kind, status=state, title="车棚",
                                deadline=timezone.now() + timedelta(days=1 if state == "OPEN" else -1))
        home = self.feed(guest, page_size=3)
        self.assertEqual(home["count"], 3)
        self.assertEqual(home["running_count"], 1)
        self.assertEqual(self.feed(guest, source="REPRESENTATIVE")["running_count"], 0)
        self.assertEqual(self.feed(guest, status="APPROVED")["running_count"], 0)
        self.assertEqual([(r["source"], r["id"]) for r in home["results"]],
                         [("COMMITTEE", live.id), ("REPRESENTATIVE", end.id), ("COMMITTEE", end.id)])
        self.assertEqual(self.feed(guest, page=2, page_size=1)["results"], home["results"][1:2])
        self.assertEqual(self.feed(guest, source="REPRESENTATIVE")["count"], 1)
        self.assertEqual(self.feed(guest, source="COMMITTEE")["count"], 2)
        self.assertEqual(self.feed(guest, q="正文", status="APPROVED", year=timezone.localtime(end.decided_at).year)["count"], 1)
        self.assertEqual(self.feed(guest, q="车棚")["count"], 1)
        self.assertEqual(self.feed(guest, scope="mine")["count"], 0)
        self.assertEqual(self.feed(guest, scope="todo")["count"], 0)

    def test_vote_and_participant_boundary(self):
        self.bound_members(1)
        voter, token = self.members[0]
        _, guest = self.make_user()
        r = self.make_res()
        self.assertFalse(self.detail(r, guest)["can_vote"])
        self.assertTrue(self.detail(r, token)["can_vote"])
        self.assertEqual(self.feed(token, scope="todo")["count"], 1)
        url = f"/resolutions/{r.pk}/votes"
        self.assert_error(self.api("post", url, {"choice": "AGREE", "revision": 2}, token=token), 409, "STALE_REVISION")
        self.assert_ok(self.api("post", url, {"choice": "AGREE", "revision": 1}, token=token))
        d = self.detail(r, token)
        self.assertTrue(d["has_voted"])
        self.assertFalse(d["can_vote"])
        self.assertEqual(d["rule"]["required"], d["participation"]["expected"] // 2 + 1)
        self.assertEqual(self.feed(token)["todo_count"], 0)
        person = self.api("get", f"/resolutions/{r.pk}/participants", token=guest).json()["results"][0]
        self.assertEqual(person["user_id"], voter.id)
        self.assertEqual(set(person), {"display_name", "user_id", "avatar_url", "voted_at"})
        closed = self.make_res(deadline=timezone.now()-timedelta(minutes=1))
        self.assertTrue(self.detail(closed, token)["deadline_passed"])
        self.assertFalse(self.detail(closed, token)["can_vote"])
        self.assertEqual(self.feed(token, scope="todo")["count"], 0)

    def test_designated_work_is_private_and_assigned(self):
        self.bound_members(2)
        reviewer, token = self.members[0]
        flow = self.make_flow(approvers=[reviewer])
        r = self.assert_ok(self.api("post", "/resolutions", {
            "title": "监控检修", "content": "北门", "approval_flow_id": flow.id,
        }, token=self.itoken), 201).json()
        self.assertEqual(self.feed(token)["count"], 0)
        self.assertEqual(self.feed(token, scope="todo")["results"][0]["id"], r["id"])
        self.assertEqual(self.feed(self.members[1][1], scope="todo")["count"], 0)
        detail = self.detail(Resolution.objects.get(pk=r["id"]), token)
        self.assertTrue(detail["can_decide"])
        self.assertTrue(detail["submitted_at"])
