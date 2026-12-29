from datetime import timedelta
from urllib.parse import urlencode

from django.utils import timezone

from apps.content.conf import INFO_INTERACTION_KEY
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

    def test_publication_tags_aggregated_and_filtered(self):
        first = self.article("甲", tags=["业主大会", "来往函件"])
        second = self.article("乙", tags=["业主大会"])
        self.article("丙")
        data = self.feed()
        self.assertEqual(data["tags"], ["业主大会", "来往函件"])
        filtered = self.feed(tag="业主大会")
        self.assertEqual(filtered["count"], 2)
        self.assertEqual({row["id"] for row in filtered["results"]}, {first, second})
        self.assertEqual(self.feed(tag="来往函件")["count"], 1)
        self.assertEqual(self.feed(tag="不存在的标签")["count"], 0)
        response = self.api("get", "/info/posts?" + urlencode({"discovery": 1, "tag": "x" * 21}),
                            token=self.member_token)
        self.assert_error(response, 400, "INVALID_QUERY")

    def test_category_configuration(self):
        path = "/admin/content/categories"
        data = {"categories": [{"name": "公示", "enabled": True}, {"name": "活动", "enabled": False}]}
        self.assertNotEqual(self.api("put", path, data, token=self.member_token).status_code, 200)
        self.assert_ok(self.api("put", path, data, token=self.admin_token))
        self.assertEqual(self.feed()["categories"], ["公示"])
        data["categories"][0]["name"] = "活动"
        self.assertEqual(self.api("put", path, data, token=self.admin_token).status_code, 400)

    def test_category_rename_updates_live_draft_and_revision_without_publishing(self):
        path = "/admin/content/categories"
        pk = self.article("原文", category="通知公告")
        self.assert_ok(self.api("patch", f"/admin/content/posts/{pk}", {
            "title": "待发布", "publication": {"category": "财务公示"}}, token=self.admin_token))
        draft = ContentPost.objects.create(created_by_admin_id=1, publication={"category": "通知公告"})
        rows = [{"original_name": "财务公示", "name": "通知公告", "enabled": True},
                {"original_name": "通知公告", "name": "财务公示", "enabled": True}]
        self.assert_ok(self.api("put", path, {"categories": rows}, token=self.admin_token))
        post = ContentPost.objects.get(pk=pk)
        draft.refresh_from_db()
        self.assertEqual(post.title, "原文")
        self.assertEqual(post.publication["category"], "财务公示")
        self.assertEqual(post.revision["publication"]["category"], "通知公告")
        self.assertEqual(draft.publication["category"], "财务公示")
        self.assertEqual(self.feed(category="财务公示")["count"], 1)
        self.assertEqual(self.feed(category="通知公告")["count"], 0)
        rows[0]["original_name"] = "不存在"
        self.assertEqual(self.api("put", path, {"categories": rows}, token=self.admin_token).status_code, 409)
        self.assertEqual(self.feed(category="财务公示")["count"], 1)

    def test_filter_count_validation_and_cursor_scope(self):
        self.article("一")
        self.article("二")
        self.assertEqual(self.feed(q="公共收益", count_only=1), {"count": 2, "interaction_enabled": True})
        cursor = self.feed(page_size=1)["next_cursor"]
        for params in ({"start": "2026-03-01", "end": "2026-02-01"}, {"sort": "id"},
                       {"cursor": cursor, "read": "unread"}, {"q": "a" * 81}):
            response = self.api("get", "/info/posts?" + urlencode({"discovery": 1, **params}),
                                token=self.member_token)
            self.assertEqual(response.status_code, 400)

    def test_interaction_setting_hides_public_data_and_preserves_history(self):
        pk = self.article("公告", featured=True)
        path = f"/info/posts/{pk}"
        token = self.member_token
        admin_path = "/admin/content/settings"

        def update(enabled, actor):
            return self.api("put", admin_path, {"values": {INFO_INTERACTION_KEY: enabled}}, token=actor)

        self.assertTrue(self.api("get", path, token=token).data["interaction_enabled"])
        comment = self.api("post", f"{path}/comments", {"body": "已有留言"}, token=token).data["comment"]
        self.assert_ok(self.api("put", f"{path}/like", {"liked": True}, token=token))
        self.assertEqual(update(False, token).status_code, 403)
        self.assertEqual(update("false", self.admin_token).status_code, 400)
        self.assert_ok(update(False, self.admin_token))

        self.assertFalse(self.api("get", path, token=token).data["interaction_enabled"])
        for sort in ("", "read_count", "comment_count"):
            data = self.feed(sort=sort)
            self.assertFalse(data["interaction_enabled"])
            self.assertEqual(len(data["results"]), 1)
            self.assertNotIn("read_count", data["results"][0])
            self.assertNotIn("like_count", data["results"][0])
            self.assertNotIn("comment_count", data["results"][0])
        for method, suffix in (("post", "read"), ("get", "engagement")):
            response = self.api(method, f"{path}/{suffix}", token=token)
            self.assertEqual(response.data, {"interaction_enabled": False})
        self.assertTrue(self.feed(read="read")["results"][0]["is_read"])
        for method, suffix, body in (
            ("get", "comments", None), ("post", "comments", {"body": "新留言"}),
            ("put", "like", {"liked": False}), ("put", f"comments/{comment['id']}/like", {"liked": True}),
        ):
            response = self.api(method, f"{path}/{suffix}", body, token=token)
            self.assertEqual((response.status_code, response.data["code"]), (403, "INFO_INTERACTION_DISABLED"))

        self.assert_ok(update(True, self.admin_token))
        row = self.feed()["results"][0]
        self.assertEqual((row["read_count"], row["like_count"], row["comment_count"]), (1, 1, 1))
        self.assertEqual(self.api("get", f"{path}/comments", token=token).data["results"][0]["body"], "已有留言")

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
