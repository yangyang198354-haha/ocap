from datetime import timedelta
from urllib.parse import urlencode

from django.utils import timezone

from apps.content.models import ContentPost, PostComment, PostRead
from tests.integration.test_content_api import ContentTestBase, para


class DiscoveryTests(ContentTestBase):
    def article(self, title, **publication):
        pk = self.create_post(title, [para("内容" * 60 + "公共收益明细")]).data["id"]
        self.assert_ok(self.api("patch", f"/admin/content/posts/{pk}", {"publication": publication},
                                token=self.admin_token))
        self.assert_ok(self.publish(pk))
        return pk

    def feed(self, **params):
        path = "/info/posts?" + urlencode({"discovery": 1, **params})
        return self.assert_ok(self.api("get", path, token=self.member_token)).data

    def test_curated_cursor_search_and_live_only(self):
        today = timezone.localdate()
        pin = self.article("置顶", pin_until=str(today), featured=True)
        feature = self.article("精选", featured=True)
        old = self.article("到期", pin_until=str(today - timedelta(days=1)))
        latest = self.article("普通文章", category="财务公示")
        self.create_post("未发布")
        self.assert_ok(self.api("patch", f"/admin/content/posts/{latest}", {"title": "修订稿"}, token=self.admin_token))
        first = self.feed(page_size=1)
        self.assertEqual(first["count"], 4)
        self.assertEqual([(i["id"], i["placement"]) for i in first["results"]],
                         [(pin, "pin"), (feature, "feature"), (latest, "")])
        second = self.feed(cursor=first["next_cursor"], page_size=1)
        self.assertEqual([i["id"] for i in second["results"]], [old])
        result = self.feed(q="公共收益", category="财务公示", start=str(today), end=str(today))
        self.assertEqual(result["count"], 1)
        self.assertIn("公共收益", result["results"][0]["summary"])
        self.assertEqual(self.feed(q="修订稿")["count"], 0)
        ContentPost.objects.filter(pk=latest).update(status="OFFLINE")
        self.assertEqual(self.feed(q="公共收益")["count"], 3)

    def test_read_is_personal_and_ranked_paging(self):
        one, two = self.article("一"), self.article("二")
        PostRead.objects.create(post_id=one, user=self.member)
        PostComment.objects.create(post_id=two, user=self.member, body="好")
        self.assertEqual(self.feed(read="unread")["results"][0]["id"], two)
        self.assertEqual(self.feed(read="read")["results"][0]["id"], one)
        _, token = self.make_user()
        other = self.api("get", "/info/posts?discovery=1&read=read", token=token)
        self.assertEqual(other.data["count"], 0)
        for sort, first in [("read_count", one), ("comment_count", two)]:
            data = self.feed(sort=sort, page_size=1)
            self.assertEqual(data["results"][0]["id"], first)
            self.assertNotEqual(self.feed(sort=sort, cursor=data["next_cursor"])["results"][0]["id"], first)

    def test_category_configuration(self):
        path = "/admin/content/categories"
        data = {"categories": [{"name": "公示", "enabled": True}, {"name": "活动", "enabled": False}]}
        self.assertNotEqual(self.api("put", path, data, token=self.member_token).status_code, 200)
        self.assert_ok(self.api("put", path, data, token=self.admin_token))
        self.assertEqual(self.feed()["categories"], ["公示"])
        data["categories"][0]["name"] = "活动"
        self.assertEqual(self.api("put", path, data, token=self.admin_token).status_code, 400)

    def test_filter_count_validation_and_cursor_scope(self):
        self.article("一")
        self.article("二")
        self.assertEqual(self.feed(q="公共收益", count_only=1), {"count": 2})
        cursor = self.feed(page_size=1)["next_cursor"]
        for params in ({"start": "2026-03-01", "end": "2026-02-01"}, {"sort": "id"},
                       {"cursor": cursor, "read": "unread"}, {"q": "a" * 81}):
            response = self.api("get", "/info/posts?" + urlencode({"discovery": 1, **params}),
                                token=self.member_token)
            self.assertEqual(response.status_code, 400)

    def test_placement_changes_only_on_publish(self):
        pk = self.article("公示")
        url = f"/admin/content/posts/{pk}"
        self.assertIn("通知公告", self.api("get", url, token=self.admin_token).data["categories"])
        for invalid in ({"pin_until": "2026-02-30"}, {"featured": "false"}, {"category": ["通知公告"]}):
            response = self.api("patch", url, {"publication": invalid}, token=self.admin_token)
            self.assertEqual(response.status_code, 400)
        data = {"publication": {"featured": True, "category": "通知公告"}}
        self.assert_ok(self.api("patch", url, data, token=self.admin_token))
        self.assertEqual(self.feed()["results"][0]["placement"], "")
        self.assert_ok(self.publish(pk))
        self.assertEqual(self.feed()["results"][0]["placement"], "feature")
        self.assertEqual(self.feed(category="通知公告")["count"], 1)
