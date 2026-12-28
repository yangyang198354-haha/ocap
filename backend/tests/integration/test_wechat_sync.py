import io
import json
import tempfile
from datetime import datetime, timezone
from unittest.mock import patch, Mock

from PIL import Image

from apps.integrations.fakes import FakeWechatMpApi
from apps.integrations.wechat_mp import set_wechat_mp_api
from apps.content.models import ContentPost, MediaItem, PlatformAccount, WechatArticle
from apps.content.wx_source import PublishedFeed, SyncError
from apps.content.wx_sync import tick
from tests.integration.test_content_api import ContentTestBase

PATH = "/admin/content/wechat-sync"
STAMP = datetime(2026, 1, 1, tzinfo=timezone.utc)


class WechatSyncTests(ContentTestBase):
    def setUp(self):
        super().setUp()
        self.account = PlatformAccount.objects.create(platform="wechat_mp", display_name="测试", auth_status="NORMAL",
                                                      created_by_admin_id=self.admin.pk)
        self.creds = self.enterContext(patch("apps.content.wx_sync.PlatformAccountService.credentials_of",
            return_value={"appid": "wx-test", "appsecret": "private-key"}))
        self.remote = self.enterContext(patch("apps.content.wx_sync.PublishedFeed")).return_value
        self.row = {"title": "公示", "content": "<p>正文</p>", "author": "业委会"}
        self.remote.catalog.return_value = {"id": (STAMP, 1, [self.row])}
        self.remote.details.return_value = [self.row]

    def change(self, action="configure", **values):
        data = {"action": action, "account_id": self.account.pk}
        if action == "configure":
            data.update(enabled=True, minutes=30, offline=False)
        return self.assert_ok(self.api("put", PATH, {**data, **values}, token=self.admin_token)).data

    def run_now(self):
        self.change("run")
        return tick()

    def test_schedule_and_incremental_update(self):
        self.assertIsNone(tick())
        self.assertEqual(self.api("get", PATH, token=self.member_token).status_code, 403)
        self.assertEqual(self.api("put", PATH, {"action":"configure", "account_id":self.account.pk,
            "enabled":True, "minutes":0, "offline":False}, token=self.admin_token).status_code, 400)
        self.change()
        self.assertEqual(tick()["counts"], {"created": 1})
        original = ContentPost.objects.get()
        self.assertEqual(original.published_at, STAMP)
        self.assertIsNone(tick())
        self.assertEqual(self.run_now()["counts"], {"skipped": 1})
        self.assertEqual(self.remote.details.call_count, 1)
        original.publication["category"] = "财务公示"
        original.save()
        self.row.update(title="最新公示", content="<p>修改正文</p>")
        self.remote.catalog.return_value = {"id": (STAMP, 2, [self.row])}
        self.assertEqual(self.run_now()["counts"], {"updated": 1})
        original.refresh_from_db()
        self.assertEqual(original.title, "最新公示")
        self.assertEqual(original.publication["category"], "财务公示")
        self.assertEqual(ContentPost.objects.count(), 1)
        self.change(enabled=False)
        self.assertIsNone(tick())

    def test_reliable_match_and_review(self):
        pk = self.create_post("公示").data["id"]
        self.publish(pk)
        ContentPost.objects.filter(pk=pk).update(published_at=STAMP)
        self.change()
        self.assertEqual(tick()["counts"], {"matched": 1})
        self.assertEqual(WechatArticle.objects.get().post_id, pk)
        other = self.create_post("待核对").data["id"]
        self.remote.catalog.return_value["second"] = (STAMP, 1, [dict(self.row, title="待核对")])
        self.remote.details.return_value = [dict(self.row, title="待核对")]
        self.assertEqual(self.run_now()["counts"]["pending"], 1)
        pending = self.api("get", PATH, token=self.admin_token).data["pending"][0]
        self.assertEqual(pending["candidates"][0]["id"], other)
        self.change("resolve", id=pending["id"], decision=other)
        self.assertEqual(tick()["counts"]["matched"], 1)
        self.assertEqual(ContentPost.objects.count(), 2)

    def test_withdrawal_policy_and_failures(self):
        self.change()
        tick()
        self.remote.catalog.return_value = {}
        self.assertEqual(self.run_now()["status"], "失败")
        self.remote.catalog.side_effect = ValueError("private-key")
        self.assertNotIn("private-key", str(self.run_now()))
        self.remote.catalog.side_effect = None
        self.remote.catalog.return_value = {"id": (STAMP, 2, [{"is_deleted": 1}])}
        self.run_now()
        self.assertEqual(ContentPost.objects.get().status, "PUBLISHED")
        self.change(offline=True)
        self.assertEqual(self.run_now()["counts"]["offline"], 1)
        self.assertEqual(ContentPost.objects.get().status, "OFFLINE")
        self.remote.catalog.return_value = {"id": (STAMP, 3, [self.row])}
        self.run_now()
        self.assertEqual(ContentPost.objects.get().status, "PUBLISHED")
        self.creds.return_value = {"appid": "another", "appsecret": "private-key"}
        self.assertEqual(self.run_now()["status"], "失败")

    def test_local_image_and_retry(self):
        self.change()
        self.row.update(content='<p>正文</p><img data-src="https://mmbiz.qpic.cn/a">',
                        thumb_url="https://mmbiz.qpic.cn/a")
        raw = io.BytesIO()
        Image.new("RGB", (4, 4)).save(raw, "PNG")
        with tempfile.TemporaryDirectory() as path, self.settings(MEDIA_ROOT=path), patch(
                "apps.content.wx_source.MediaService.fetch_remote", return_value=[raw.getvalue()]) as fetch:
            self.row["thumb_url"] = "https://localhost/a"
            self.assertEqual(tick()["status"], "失败")
            self.assertFalse(MediaItem.objects.exists())
            self.row["thumb_url"] = "https://mmbiz.qpic.cn/a"
            result = self.run_now()
            self.assertEqual(result["counts"], {"created": 1}, result)
            self.assertEqual(fetch.call_count, 2)
            post = ContentPost.objects.get()
            self.assertEqual(post.publication["cover_media_id"], str(MediaItem.objects.get().pk))
            self.assertEqual(post.media_links.count(), 1)

    def test_two_missing_scans_and_manual_post_protection(self):
        manual = self.create_post("手工文章").data["id"]
        self.publish(manual)
        self.change(offline=True)
        tick()
        self.remote.catalog.return_value = {"another": (STAMP, 1, [{"is_deleted": 1}])}
        self.assertEqual(self.run_now()["counts"]["missing"], 1)
        self.assertEqual(ContentPost.objects.filter(status="PUBLISHED").count(), 2)
        self.assertEqual(self.run_now()["counts"]["offline"], 1)
        self.assertEqual(ContentPost.objects.get(status="PUBLISHED").pk, manual)

    def test_disabled_settings_and_revision_protection(self):
        self.assertFalse(self.change(enabled=False)["enabled"])
        self.assertIsNone(tick())
        self.change()
        tick()
        post = ContentPost.objects.get()
        post.title = "本地修改"
        post.save()
        self.assertEqual(self.run_now()["counts"], {"updated": 1})
        post.refresh_from_db()
        self.assertEqual(post.title, "公示")
        post.revision = {"title":"修订", "doc":post.doc}
        post.save()
        self.remote.catalog.return_value = {"id": (STAMP, 2, [self.row])}
        self.assertEqual(self.run_now()["status"], "失败")
        post.refresh_from_db()
        self.assertEqual(post.revision["title"], "修订")

    def test_api_pagination_incomplete_and_token_refresh(self):
        with patch("apps.content.wx_source.WechatTokenService.get_token", side_effect=["old", "new"]), patch(
                "apps.content.wx_source.requests.post") as send:
            source = PublishedFeed(self.account, {})
            item = {"article_id":"a", "content":{"create_time":123, "news_item":[self.row]}}
            page = {"total_count":2, "item_count":1, "item":[item]}
            send.side_effect = [Mock(content=json.dumps(p)) for p in [
                {"errcode":42001}, page, {**page, "item":[dict(item, article_id="b")]}, page, page]]
            self.assertEqual(list(source.catalog(lambda: None)), ["a", "b"])
            self.assertEqual(send.call_args.kwargs["json"]["offset"], 1)
            self.assertEqual(send.call_args.kwargs["params"]["access_token"], "new")
            with self.assertRaises(SyncError):
                source.catalog(lambda: None)


class WechatAccountSyncTests(ContentTestBase):
    def test_saved_account_to_member_feed_and_account_change(self):
        set_wechat_mp_api(FakeWechatMpApi())
        self.addCleanup(set_wechat_mp_api, None)
        accounts = "/admin/content/platform-accounts"
        credentials = {"appid": "wxadapt0001", "appsecret": "DUMMY-ADAPTER-SECRET"}
        account = self.assert_ok(self.api("post", accounts, {"platform": "wechat_mp",
            "display_name": "公众号", "credentials": credentials}, token=self.admin_token), 201).data
        self.assert_ok(self.api("put", PATH, {"account_id":account["id"], "action":"configure",
            "enabled":True, "minutes":15, "offline":False}, token=self.admin_token))
        item = {"article_id":"batch", "content":{"create_time":int(STAMP.timestamp()), "update_time":123,
                "news_item":[{"title":"文章甲"}, {"title":"文章乙"}]}}
        page = {"item_count":1, "total_count":1, "item":[item]}
        detail = {"news_item":[{"title":"文章甲", "content":"<p>第一篇</p>"},
                               {"title":"文章乙", "content":"<p>第二篇</p>"}]}
        with patch("apps.content.wx_source.requests.post", side_effect=[
                Mock(content=json.dumps(p)) for p in (page, detail)]) as send:
            self.assertEqual(tick()["counts"], {"created":2})
            self.assertEqual(send.call_count, 2)
        data = self.api("get", "/info/posts?discovery=1", token=self.member_token).data
        self.assertEqual({row["title"] for row in data["results"]}, {"文章甲", "文章乙"})
        self.assert_ok(self.api("patch", accounts + "/" + str(account["id"]),
            {"credentials":{"appid":"wxadapt0002"}}, token=self.admin_token))
        data = self.api("get", PATH, token=self.admin_token).data
        self.assertFalse(data["enabled"])
        self.assertNotIn(credentials["appsecret"], str(data))
        self.assertIsNone(tick())
