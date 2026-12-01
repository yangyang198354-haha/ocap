"""文章互动 API：鉴权、去重计数、跨文隔离、多层回复与纯文本。"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.content.engagement import merge_reactions
from apps.content.models import CommentLike, ContentPost, PostComment, PostLike, PostRead
from tests.support import ApiTestBase


class ContentEngagementTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.user, self.token = self.make_user(nickname="邻居甲")
        self.other, self.other_token = self.make_user(nickname="邻居乙")
        self.post = ContentPost.objects.create(title="公告", status="PUBLISHED", created_by_admin_id=1,
                                               published_at=timezone.now())
        self.base = f"/info/posts/{self.post.id}"

    def call(self, method, suffix, data=None, token=None):
        return self.api(method, self.base + suffix, data, token=token or self.token)

    def comment(self, body="你好😊", parent_id=None, token=None):
        response = self.call("post", "/comments", {"body": body, "parent_id": parent_id}, token)
        self.assertEqual(response.status_code, 201, response.content)
        return response.data["comment"]

    def test_reads_unique_per_user_and_likes_idempotent(self):
        for _ in range(2):
            self.assertEqual(self.call("post", "/read").data["read_count"], 1)
        self.assertEqual(self.call("post", "/read", token=self.other_token).data["read_count"], 2)
        for _ in range(2):
            stats = self.call("put", "/like", {"liked": True}).data
            self.assertEqual((stats["like_count"], stats["liked"]), (1, True))
        other = self.call("get", "/engagement", token=self.other_token).data
        self.assertEqual((other["like_count"], other["liked"]), (1, False))
        self.call("put", "/like", {"liked": True}, self.other_token)
        for _ in range(2):
            stats = self.call("put", "/like", {"liked": False}).data
            self.assertEqual((stats["like_count"], stats["liked"]), (1, False))

    def test_nested_replies_identity_emoji_and_comment_likes(self):
        root = self.comment("支持👏\n谢谢大家 <script>alert(1)</script>")
        child = self.comment("回复甲❤️", root["id"], self.other_token)
        nested = self.comment("回复乙😊", child["id"])
        self.assertEqual(nested["root_id"], root["id"])
        self.assertEqual(nested["reply_to"], {"id": self.other.id, "name": "邻居乙"})
        self.assertEqual(root["author"], {"id": self.user.id, "name": "邻居甲"})
        for cid in (root["id"], child["id"], nested["id"]):
            for _ in range(2):
                result = self.call("put", f"/comments/{cid}/like", {"liked": True}).data
                self.assertEqual((result["like_count"], result["liked"]), (1, True))
            self.assertFalse(self.call("put", f"/comments/{cid}/like", {"liked": False}).data["liked"])
        roots = self.call("get", "/comments").data
        self.assertEqual(roots["count"], 1)
        self.assertEqual(roots["results"][0]["reply_count"], 2)
        self.assertIn("<script>", roots["results"][0]["body"])
        replies = self.call("get", f'/comments?thread_id={root["id"]}&page_size=1').data
        self.assertEqual(replies["count"], 2)
        self.assertEqual(replies["results"][0]["id"], nested["id"])
        second = self.call("get", f'/comments?thread_id={root["id"]}&page_size=1&page=2').data
        self.assertEqual(second["results"][0]["id"], child["id"])
        self.assertEqual(self.call("get", "/engagement").data["comment_count"], 3)

    def test_validation_does_not_create_invalid_data(self):
        for body in ("", "  \n ", "x" * 1001, [], None):
            self.assertEqual(self.call("post", "/comments", {"body": body}).status_code, 400)
        for parent in (0, True, "x", [], 10**30):
            self.assertEqual(self.call("post", "/comments", {"body": "x", "parent_id": parent}).status_code, 400)
        for liked in (None, "true", 1, []):
            self.assertEqual(self.call("put", "/like", {"liked": liked}).status_code, 400)
        self.assertEqual(self.call("post", "/comments", []).status_code, 400)
        self.assertEqual(self.call("get", "/comments?page=x").status_code, 400)
        self.assertEqual(PostComment.objects.count(), 0)
        self.assertEqual(PostLike.objects.count(), 0)

    def test_cross_post_replies_likes_and_thread_queries_rejected(self):
        root = self.comment()
        other = ContentPost.objects.create(title="另一个公告", status="PUBLISHED", created_by_admin_id=1)
        prefix = f"/info/posts/{other.id}"
        for method, suffix, data in (
            ("post", "/comments", {"body": "x", "parent_id": root["id"]}),
            ("put", f'/comments/{root["id"]}/like', {"liked": True}),
            ("get", f'/comments?thread_id={root["id"]}', None),
        ):
            self.assertEqual(self.api(method, prefix + suffix, data, token=self.token).status_code, 404)

    def test_all_interactions_require_member_and_published_post(self):
        root = self.comment()
        _, admin_token = self.make_admin()
        endpoints = [("get", "/engagement", None), ("post", "/read", {}), ("put", "/like", {"liked": True}),
                     ("get", "/comments", None), ("post", "/comments", {"body": "x"}),
                     ("put", f'/comments/{root["id"]}/like', {"liked": True})]
        for method, suffix, data in endpoints:
            self.assertEqual(self.api(method, self.base + suffix, data).status_code, 401)
            self.assertEqual(self.api(method, self.base + suffix, data, token=admin_token).status_code, 403)
        for status in ("DRAFT", "OFFLINE"):
            self.post.status = status
            self.post.save(update_fields=["status"])
            for method, suffix, data in endpoints:
                self.assertEqual(self.call(method, suffix, data).status_code, 404)
        self.assertEqual(PostRead.objects.count(), 0)
        self.assertEqual(PostLike.objects.count(), 0)
        self.assertEqual(CommentLike.objects.count(), 0)
        self.assertEqual(PostComment.objects.count(), 1)

    def test_root_pagination_and_duplicate_database_constraints(self):
        for _ in range(3):
            self.comment()
        data = self.call("get", "/comments?page_size=2").data
        self.assertEqual((data["count"], len(data["results"])), (3, 2))
        self.assertEqual(len(self.call("get", "/comments?page_size=2&page=2").data["results"]), 1)
        for model in (PostRead, PostLike):
            model.objects.create(post=self.post, user=self.user)
            with self.assertRaises(IntegrityError), transaction.atomic():
                model.objects.create(post=self.post, user=self.user)

    def test_account_merge_deduplicates_interactions(self):
        root = self.comment()
        for model, target, value in ((PostRead, "post_id", self.post.id), (PostLike, "post_id", self.post.id),
                                     (CommentLike, "comment_id", root["id"])):
            for user in (self.user, self.other):
                model.objects.create(user=user, **{target: value})
            merge_reactions(model, target, self.user.id, self.other.id)
            self.assertEqual(model.objects.count(), 1)
            self.assertEqual(model.objects.get().user_id, self.user.id)
