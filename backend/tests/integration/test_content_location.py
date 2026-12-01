from unittest.mock import Mock, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, RequestFactory, override_settings

from apps.content.location import publication_city, publishing_ip
from tests.integration.test_content_api import ContentTestBase


@override_settings(TRUSTED_PROXY_ADDRS={"127.0.0.1", "::1"}, CONTENT_IP_CITY_LOOKUP_ENABLED=True)
class PublicationCityTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def request(self, remote="127.0.0.1", forwarded=""):
        return RequestFactory().post("/publish", REMOTE_ADDR=remote, HTTP_X_FORWARDED_FOR=forwarded)

    def test_multiple_trusted_proxies_and_untrusted_headers(self):
        self.assertEqual(publishing_ip(self.request(forwarded="6.6.6.6, 8.8.8.8, 127.0.0.1, ::1")), "8.8.8.8")
        self.assertEqual(publishing_ip(self.request(remote="8.8.4.4", forwarded="1.1.1.1")), "8.8.4.4")
        for remote, forwarded in (("127.0.0.1", ""), ("192.168.1.2", "8.8.8.8"),
                                   ("127.0.0.1", "8.8.8.8, bad"), ("224.0.0.1", "")):
            self.assertIsNone(publishing_ip(self.request(remote, forwarded)))

    @patch("apps.content.location.requests.get")
    def test_city_only_lookup_is_https_localized_and_cached(self, lookup):
        lookup.return_value = Mock(status_code=200)
        lookup.return_value.json.return_value = {"success": True, "city": "成都市"}
        request = self.request(forwarded="8.8.8.8, 127.0.0.1")
        self.assertEqual(publication_city(request), "成都市")
        self.assertEqual(publication_city(request), "成都市")
        lookup.assert_called_once_with("https://ipwho.is/8.8.8.8", params={"lang": "zh-CN", "fields": "success,city"},
                                       timeout=(1, 2), allow_redirects=False)

    @patch("apps.content.location.requests.get")
    def test_private_and_missing_ips_never_query_service(self, lookup):
        self.assertEqual(publication_city(self.request()), "未知")
        self.assertEqual(publication_city(self.request(remote="192.168.1.2")), "未知")
        lookup.assert_not_called()

    @patch("apps.content.location.requests.get", side_effect=requests.Timeout())
    def test_lookup_failure_does_not_invent_city(self, lookup):
        self.assertEqual(publication_city(self.request(remote="8.8.8.8")), "未知")


class PublishCityApiTests(ContentTestBase):
    @patch("apps.content.views_admin.publication_city", return_value="成都市")
    def test_publish_ignores_manual_city_and_saves_detected_city(self, city):
        post_id = self.create_post().data["id"]
        saved = self.api("patch", f"/admin/content/posts/{post_id}",
                         {"publication": {"author": "业委会", "location": "手工伪造地点"}}, token=self.admin_token)
        self.assertEqual(saved.data["publication"]["location"], "")
        published = self.api("post", f"/admin/content/posts/{post_id}/publish",
                             {"location": "伪造城市"}, token=self.admin_token)
        self.assert_ok(published)
        self.assertEqual(published.data["publication"]["location"], "成都市")
        self.assertNotIn("ip", published.data["publication"])
        unchanged = self.api("patch", f"/admin/content/posts/{post_id}",
                             {"publication": {"author": "业委会", "location": "再次伪造"}}, token=self.admin_token)
        self.assertFalse(unchanged.data["has_revision"])
        self.assertEqual(unchanged.data["publication"]["location"], "成都市")
