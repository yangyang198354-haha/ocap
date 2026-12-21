import io
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import override_settings
from PIL import Image, ImageDraw

from apps.content.covers import sign_cover_url
from apps.content.media import MediaService, sign_media_url
from apps.content.models import MediaItem
from tests.integration.test_content_api import ContentTestBase, PNG


class CoverThumbnailTests(ContentTestBase):
    def setUp(self):
        super().setUp()
        # 缓存路径包含素材 UUID 和完整摘要，长系统临时目录可能超过 Windows 路径上限。
        cache_root = settings.BASE_DIR / "var"
        cache_root.mkdir(exist_ok=True)
        files = tempfile.TemporaryDirectory(prefix="ocap-cover-test-", dir=cache_root)
        self.addCleanup(files.cleanup)
        override = override_settings(MEDIA_ROOT=files.name)
        override.enable()
        self.addCleanup(override.disable)

    def image_upload(self, width=2400, height=1600, transparent=False):
        image = Image.new("RGBA" if transparent else "RGB", (width, height),
                          (255, 0, 0, 0) if transparent else (255, 0, 0))
        ImageDraw.Draw(image).rectangle((width // 2, 0, width, height), fill=(0, 0, 255, 255) if transparent else (0, 0, 255))
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        data = stream.getvalue()
        response = self.upload_media(data)
        self.assert_ok(response, 201)
        return response.data["id"], data

    def read_image(self, url):
        response = self.client_for().get(url)
        self.assertEqual(response.status_code, 200)
        content = b"".join(response.streaming_content)
        response.close()
        image = Image.open(io.BytesIO(content))
        image.load()
        return image, content

    def test_selected_region_is_separate_small_cached_image_and_original_unchanged(self):
        media_id, original = self.image_upload()
        crop = {"x": .5, "y": .25, "width": .5, "height": .3191489361702128}
        url = sign_cover_url(media_id, crop)
        image, data = self.read_image(url)
        self.assertEqual(image.size, (960, 409))
        self.assertLess(len(data), len(original))
        r, g, b = image.getpixel((480, 300))
        self.assertGreater(b, 240)
        self.assertLess(r, 10)
        row = MediaItem.objects.get(id=media_id)
        self.assertEqual((Path(settings.MEDIA_ROOT) / row.storage_path).read_bytes(), original)
        with patch("apps.content.covers.Image.open", side_effect=AssertionError("cache should avoid decoding")):
            _, again = self.read_image_without_decoding(url)
        self.assertEqual(again, data)

    def read_image_without_decoding(self, url):
        response = self.client_for().get(url)
        self.assertEqual(response.status_code, 200)
        data = b"".join(response.streaming_content)
        response.close()
        return None, data

    def test_existing_post_without_crop_also_gets_thumbnail_url_and_no_upscaling(self):
        media_id, _ = self.image_upload(160, 100)
        post_id = self.create_post().data["id"]
        response = self.api("patch", f"/admin/content/posts/{post_id}",
                            {"publication": {"cover_media_id": media_id}}, token=self.admin_token)
        self.assert_ok(response)
        self.assert_ok(self.publish(post_id))
        listing = self.api("get", "/info/posts", token=self.member_token)
        publication = listing.data["results"][0]["publication"]
        admin_listing = self.api("get", "/admin/content/posts?status=PUBLISHED", token=self.admin_token)
        self.assert_ok(admin_listing)
        admin_publication = admin_listing.data["results"][0]["publication"]
        self.assertEqual(admin_publication["cover_media_id"], media_id)
        admin_image, _ = self.read_image(admin_publication["cover_thumbnail_url"])
        self.assertEqual(admin_image.size, (160, 68))
        self.assertNotEqual(publication["cover_url"], publication["cover_thumbnail_url"])
        image, _ = self.read_image(publication["cover_thumbnail_url"])
        self.assertEqual(image.size, (160, 68))

    def test_signed_crop_cannot_be_changed_or_reused_for_another_image(self):
        media_id, _ = self.image_upload()
        other_id, _ = self.image_upload()
        url = sign_cover_url(media_id)
        self.assertEqual(self.client_for().get(url.replace(media_id, other_id)).status_code, 403)
        self.assertEqual(self.client_for().get(url + "x").status_code, 403)
        self.assertEqual(self.client_for().get(sign_cover_url(media_id, ttl_seconds=-1)).status_code, 403)
        self.assertEqual(self.client_for().get(sign_media_url(media_id).replace("/file?", "/cover?")).status_code, 403)
        red, _ = self.read_image(sign_cover_url(media_id, {"x": 0, "y": .25, "width": .5, "height": .3191489361702128}))
        blue, _ = self.read_image(sign_cover_url(media_id, {"x": .5, "y": .25, "width": .5, "height": .3191489361702128}))
        self.assertGreater(red.getpixel((480, 300))[0], 240)
        self.assertGreater(blue.getpixel((480, 300))[2], 240)

    def test_transparency_is_preserved_and_cached_files_are_removed_with_source(self):
        media_id, _ = self.image_upload(320, 200, transparent=True)
        image, _ = self.read_image(sign_cover_url(media_id))
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        folder = Path(settings.MEDIA_ROOT) / "content_covers" / media_id
        self.assertTrue(folder.is_dir())
        with self.captureOnCommitCallbacks(execute=True):
            MediaService.delete(media_id, admin=self.admin)
        self.assertFalse(folder.exists())

    def test_corrupt_image_and_subpixel_crop_fail_cleanly(self):
        media_id = self.upload_media(PNG).data["id"]
        self.assertEqual(self.client_for().get(sign_cover_url(media_id)).status_code, 400)
        media_id, _ = self.image_upload(64, 64)
        crop = {"x": 0, "y": 0, "width": .0001, "height": .0001}
        self.assertEqual(self.client_for().get(sign_cover_url(media_id, crop)).status_code, 400)
