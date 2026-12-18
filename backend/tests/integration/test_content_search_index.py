"""信息公开文章正文/图片 OCR 检索索引测试。"""
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import tag

from apps.content.models import ContentJob, ContentPost, ContentPostSearch, MediaItem, MediaText
from apps.content.posts import PostService
from apps.content.search_index import SearchIndexService
from apps.cyber.providers import ProviderError
from apps.cyber.skills import query_skill
from tests.content_support import ContentRoundBase
from tests.integration.test_content_api import PNG, para


def image_node(media_id, alt="现场照片"):
    return {"type": "image", "attrs": {"mediaId": media_id, "alt": alt}}


@tag("integration")
class ContentSearchIndexTests(ContentRoundBase):
    def setUp(self):
        super().setUp()
        self.owner, self.owner_token, _ = self.make_owner()

    def published_post(self, *, title="年度公告", body="电梯维修正文", with_image=True):
        media_id = self.upload_media(PNG, "scan.png").data["id"] if with_image else None
        content = [para(body)]
        if media_id:
            content.append(image_node(media_id))
        post_id = self.create_post(title=title, content=content).data["id"]
        response = self.publish(post_id)
        self.assert_ok(response)
        return post_id, media_id, response.data

    def test_publish_indexes_body_and_queues_ocr(self):
        post_id, media_id, detail = self.published_post()
        index = ContentPostSearch.objects.get(post_id=post_id)
        self.assertIn("电梯维修正文", index.body_text)
        self.assertEqual(index.ocr_state, "PENDING")
        self.assertEqual(detail["searchability"]["state"], "PENDING")
        self.assertIn("OCR_PENDING", detail["searchability"]["reasons"])
        self.assertTrue(ContentJob.objects.filter(kind="POST_INDEX", subject_id=str(post_id)).exists())
        self.assertEqual(query_skill(self.owner, "public_info", "扫描专用词"), [])

        with patch("apps.content.search_index.ocr_image", return_value="扫描专用词 年度审计"):
            result = SearchIndexService.index_post(post_id)

        self.assertEqual(result["state"], "COMPLETE")
        self.assertEqual(MediaText.objects.get(media_id=media_id).state, "READY")
        ocr_hits = query_skill(self.owner, "public_info", "扫描专用词")
        self.assertEqual([row["id"] for row in ocr_hits], [post_id])
        self.assertIn("扫描专用词", ocr_hits[0]["text"])
        body_hits = query_skill(self.owner, "public_info", "电梯维修")
        self.assertEqual([row["id"] for row in body_hits], [post_id])

    def test_ocr_failure_is_visible(self):
        post_id, media_id, _ = self.published_post()
        with patch("apps.content.search_index.ocr_image", side_effect=RuntimeError("boom")):
            result = SearchIndexService.index_post(post_id)
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(MediaText.objects.get(media_id=media_id).state, "FAILED")
        snapshot = SearchIndexService.searchability(PostService.get(post_id))
        self.assertEqual(snapshot["state"], "FAILED")
        self.assertIn("OCR_FAILED", snapshot["reasons"])

    def test_ocr_busy_retries_and_empty_text_is_not_failure(self):
        _, media_id, _ = self.published_post()
        media = MediaItem.objects.get(id=media_id)
        with patch("apps.content.search_index.ocr_image",
                   side_effect=[ProviderError("LOCAL_BUSY"), "重试后识别文字"]):
            row = SearchIndexService.ocr_media(media, retry_failed=True)
        self.assertEqual((row.state, row.text), ("READY", "重试后识别文字"))

        MediaText.objects.filter(media=media).delete()
        with patch("apps.content.search_index.ocr_image", side_effect=ProviderError("LOCAL_EMPTY_TEXT")):
            row = SearchIndexService.ocr_media(media, retry_failed=True)
        self.assertEqual((row.state, row.error_code), ("EMPTY", ""))

    def test_worker_processes_post_index_job(self):
        post_id, _, _ = self.published_post()
        job = ContentJob.objects.get(kind="POST_INDEX", subject_id=str(post_id))
        with patch("apps.content.search_index.ocr_image", return_value="扫描件识别文字"):
            call_command("run_content_worker", "--once")
        job.refresh_from_db()
        self.assertEqual(job.status, "SUCCEEDED")
        self.assertEqual(ContentPostSearch.objects.get(post_id=post_id).ocr_state, "COMPLETE")

    def test_text_only_post_has_no_ocr_job(self):
        post_id, _, detail = self.published_post(title="纯文字通知", body="这是一段足够长的正文内容",
                                                 with_image=False)
        index = ContentPostSearch.objects.get(post_id=post_id)
        self.assertEqual(index.ocr_state, "NO_IMAGES")
        self.assertFalse(ContentJob.objects.filter(kind="POST_INDEX", subject_id=str(post_id)).exists())
        self.assertEqual(detail["searchability"]["state"], "NO_IMAGES")

    def test_backfill_deduplicates_and_reuses_valid_cache(self):
        post_id, _, _ = self.published_post()
        ContentJob.objects.filter(kind="POST_INDEX").delete()
        ContentPostSearch.objects.filter(post_id=post_id).delete()
        draft_id = self.create_post().data["id"]
        for count in (1, 0):
            output = StringIO()
            call_command("index_content_search", stdout=output)
            self.assertIn(f"ocr_queued={count}", output.getvalue())
        self.assertFalse(ContentPostSearch.objects.filter(post_id=draft_id).exists())
        self.assertEqual(ContentJob.objects.filter(kind="POST_INDEX").count(), 1)
        with patch("apps.cyber.providers.ocr", return_value="公告正文") as ocr:
            for _ in range(2):
                SearchIndexService.index_post(post_id)
            ocr.assert_called_once_with(PNG, "image/png")

    def test_rebuild_uses_current_doc_when_ocr_finishes(self):
        post_id, _, _ = self.published_post()
        def replace_doc(*args):
            ContentPost.objects.filter(pk=post_id).update(doc={"type": "doc", "content": [para("新版正文")]})
            return "旧图内容"
        with patch("apps.content.search_index.ocr_image", side_effect=replace_doc):
            SearchIndexService.index_post(post_id)
        row = ContentPostSearch.objects.get(post_id=post_id)
        self.assertEqual((row.body_text, row.ocr_text, row.image_count), ("新版正文", "", 0))

    def test_offline_post_skipped_and_failed_ocr_can_be_recovered(self):
        post_id, _, _ = self.published_post()
        with patch("apps.content.search_index.ocr_image", side_effect=RuntimeError):
            call_command("run_content_worker", "--once")
        self.assertEqual(ContentPostSearch.objects.get(post_id=post_id).ocr_state, "FAILED")
        call_command("index_content_search", "--post-id", str(post_id), stdout=StringIO())
        with patch("apps.content.search_index.ocr_image", return_value="补录") as ocr:
            call_command("run_content_worker", "--once")
            self.assertEqual(ContentPostSearch.objects.get(post_id=post_id).ocr_text, "补录")
            ContentPost.objects.filter(pk=post_id).update(status="OFFLINE")
            self.assertEqual(SearchIndexService.index_post(post_id)["state"], "SKIPPED")
            ocr.assert_called_once()

    def test_enqueue_failure_does_not_rollback_publication(self):
        with self.assertLogs("apps.content.posts", level="ERROR"), patch(
                "apps.content.jobs.JobService.enqueue", side_effect=RuntimeError("queue unavailable")):
            post_id, _, _ = self.published_post()
        self.assertEqual(ContentPost.objects.get(pk=post_id).status, "PUBLISHED")
