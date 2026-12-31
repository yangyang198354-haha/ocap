import base64
import io
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops, ImageStat
from apps.residency import invitations
from django.test import override_settings
from django.utils import timezone
from apps.residency.models import Invitation, Membership, ResidentApplication
from tests.support import ApiTestBase


@override_settings(INVITE_WEB_BASE_URL="https://example.test/ocap/")
class InvitationTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.owner, self.token, self.unit = self.make_owner()
        self.user, self.other = self.make_user()
        self.data = {"kind": "resident", "unit_id": self.unit.pk}

    def post(self, path, data, token=None):
        return self.api("post", "/invitations" + path, data, token or self.token)

    def test_theme_changes_only_cover(self):
        for data in ({"kind": "owner"}, self.data):
            original = self.post("", data).data
            for theme in ("bento", "terminal", "neon"):
                with self.subTest(theme=theme, kind=data["kind"]):
                    card = self.post("", dict(data, theme=theme)).data
                    self.assertEqual(card["url"], original["url"])
                    self.assertEqual(card["expires_at"], original["expires_at"])
                    prefix, payload = card["poster"].split(",")
                    self.assertEqual(prefix, "data:image/jpeg;base64")
                    self.assertLess(len(payload), 900000)
                    folder = Path(invitations.__file__).with_name("covers")
                    with Image.open(io.BytesIO(base64.b64decode(payload))) as image, \
                            Image.open(folder / f"{theme}-{data['kind']}.jpg") as expected:
                        diff = ImageChops.difference(image.crop((0, 0, 1020, 570)), expected)
                        self.assertLess(max(ImageStat.Stat(diff).mean), 4)
                        self.assertLess(image.crop((0, 595, image.width, image.height)).convert("L").getextrema()[0], 10)
        self.assertEqual(self.post("", dict(self.data, theme="../unknown")).status_code, 400)

    @override_settings(INVITE_MINIAPP_CODE=True)
    @patch("apps.residency.invitations.get_wechat_client")
    def test_miniapp_code_and_fallback(self, client):
        from apps.integrations.wechat import WeChatError
        stream = io.BytesIO()
        Image.new("RGB", (430, 430), "white").save(stream, "PNG")
        code = client.return_value.invitation_code
        code.return_value = stream.getvalue()
        invite = self.post("", self.data).data
        code.assert_called_once_with(invite["token"])
        code.side_effect = WeChatError("UPSTREAM_DOWN")
        fallback = self.post("", self.data).data
        self.assertEqual(invite["url"], fallback["url"])
        self.assertNotEqual(invite["poster"], fallback["poster"])

    def test_owner_only_and_private(self):
        self.assertEqual(self.post("", self.data, self.other).status_code, 403)
        self.assertEqual(self.post("", dict(self.data, unit_id=self.make_unit().pk)).status_code, 403)
        invite = self.post("", {"kind": "owner"}).data
        self.assertTrue(invite["url"].startswith("https://example.test/ocap/join#"))
        self.assertTrue(invite["poster"].startswith("data:image/png;base64,"))
        for _ in range(2):
            self.assertEqual(self.post("/resolve", {"token": invite["token"]}, self.other).data, {"kind":"owner"})

    def test_one_application_only(self):
        key = self.post("", self.data).data["token"]
        self.assertEqual(self.post("/resolve", {"token": key}, self.other).data["unit_id"], self.unit.pk)
        data = {"unit_id": self.unit.pk, "invite_token": key, "applicant_name": "李明"}
        def apply(payload, token):
            return self.api("post", "/resident-applications", payload, token).status_code
        self.assertEqual(apply(dict(data, unit_id=999999), self.other), 409)
        self.assertEqual(apply(data, self.other), 201)
        self.assertEqual(apply(data, self.make_user()[1]), 409)
        self.assertEqual(self.post("/resolve", {"token": key}, self.other).data["status"], "PENDING")
        self.assertEqual(ResidentApplication.objects.get().status, "PENDING")
        self.assertFalse(Membership.objects.filter(user=self.user).exists())
        app = ResidentApplication.objects.get()
        result = self.api("post", f"/resident-applications/{app.id}/decision",
                          {"decision": "APPROVE"}, self.token)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.post("/resolve", {"token": key}, self.other).data["status"], "APPROVED")
        self.assertTrue(Membership.objects.filter(user=self.user, role="RESIDENT").exists())

    def test_revoke_expire_and_lost_ownership(self):
        for action in ["revoke", "expire", "lose"]:
            key = {"token": self.post("", self.data).data["token"]}
            if action == "revoke":
                self.assertEqual(self.post("/revoke", key, self.other).status_code, 403)
                self.assertEqual(self.post("/revoke", key).status_code, 200)
            elif action == "expire":
                Invitation.objects.update(expires_at=timezone.now())
            else:
                Membership.objects.update(ended_at=timezone.now())
            self.assertEqual(self.post("/resolve", key, self.other).status_code, 410)
