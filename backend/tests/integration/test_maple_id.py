from datetime import timedelta
from unittest.mock import patch

from apps.core.models import RateLimit
from apps.integrations.fakes import FakeSmsGateway, FakeWeChatClient

from django.utils import timezone

from apps.accounts.models import User, WeChatIdentity
from apps.accounts.services import AccountService
from tests.support import ApiTestBase, next_phone, next_account_no


class MapleTests(ApiTestBase):
    def test_phone_registration_password_and_change(self):
        phone = next_phone()
        data = {"phone": phone, "code": self.request_code(phone), "client": "miniapp"}
        self.assert_error(self.api("post", "/auth/register", data), 400, "PRIVACY_CONSENT_REQUIRED")
        data.update(privacy_agreed=True, privacy_version="2026-12-02")
        result = self.assert_ok(self.api("post", "/auth/register", data), 201).data
        token = result["token"]
        user = self.user_of(token)
        self.assertRegex(user.maple_id, r"^hf_[a-z0-9]{6}$")
        self.assertNotIn(user.account_no, str(result))
        self.assertFalse(result["user"]["has_password"])
        password = "MaplePass2026"
        self.assert_ok(self.api("put", "/me/password", {"password": password, "password_confirm": password},
                                token=token), 204)

        def login(key):
            return self.api("post", "/auth/login/password", {"identifier": key, "password": password})

        self.assert_error(login(user.account_no), 400, "LOGIN_FAILED")
        self.assert_ok(login(user.maple_id))
        change = {"maple_id": "Bear_2026"}
        self.assertTrue(self.api("get", "/me/maple-id", change, token=token).data["available"])
        RateLimit.objects.filter(key=f"code:int:{phone}").delete()
        code = self.request_me_code(token, "MAPLE_CHANGE")
        self.assert_error(self.api("put", "/me/maple-id", {**change, "code": "bad"}, token=token), 400)
        self.assert_ok(self.api("put", "/me/maple-id", {**change, "code": code}, token=token))
        self.assert_error(login(user.maple_id), 400)
        self.assert_ok(login(phone))
        self.assert_ok(login("BEAR_2026"))
        profile = self.api("get", "/me/profile", token=token).data
        self.assertEqual(profile["maple_id"], "bear_2026")
        self.assertTrue(profile["has_password"])
        self.assertNotIn("account_no", profile)
        self.assert_error(self.api("put", "/me/maple-id", change, token=token), 409, "MAPLE_LOCKED")
        for value in (user.maple_id, "bear_2026", "official"):
            self.assertFalse(self.api("get", "/me/maple-id", {"maple_id": value}, token=token).data["available"])
        for value in ("abc", "1234567890", "a!" * 4, "z" * 21):
            self.assert_error(self.api("get", "/me/maple-id", {"maple_id": value}, token=token), 400)
        User.objects.filter(pk=user.pk).update(maple_changed_at=timezone.now()-timedelta(days=181))
        self.assert_error(self.api("put", "/me/maple-id", {"maple_id": "new-name", "code": code}, token=token), 400)

    def test_shared_sms_template_does_not_allow_cancel_code_for_rename(self):
        user, token = self.make_user()
        code = self.request_me_code(token, "CANCEL")
        data = {"maple_id": "new-id", "code": code}
        self.assert_error(self.api("put", "/me/maple-id", data, token=token), 400)
        self.assertEqual(self.user_of(token).maple_id, user.maple_id)
        AccountService.verify_code(target=user.phone, purpose="CANCEL", code=code)

    def test_cannot_redirect_sms_or_take_another_users_id(self):
        user, token = self.make_user()
        other, _ = self.make_user()
        payload = {"purpose": "MAPLE_CHANGE", "target": other.phone}
        self.assert_ok(self.api("post", "/me/codes", payload, token=token), 202)
        target, code, purpose = FakeSmsGateway.shared().sent[-1]
        self.assertEqual((target, purpose), (user.phone, "MAPLE_CHANGE"))
        data = {"code": code, "maple_id": other.maple_id.upper()}
        self.assert_error(self.api("put", "/me/maple-id", data, token=token), 409, "MAPLE_TAKEN")
        data["maple_id"] = "new-id"
        self.assert_ok(self.api("put", "/me/maple-id", data, token=token))
        user.refresh_from_db()
        self.assertEqual(user.maple_id, "new-id")

    @patch("apps.accounts.maple.get_wechat_client", FakeWeChatClient)
    def test_wechat_must_match_and_phone_merge_keeps_primary(self):
        owner, _ = self.make_user()
        user = User.objects.create(account_no=next_account_no())
        WeChatIdentity.objects.create(user=user, channel="MINIAPP", openid="openid_good")
        token = AccountService.issue_token(user)
        payload = {"maple_id": "wx_user", "wx_code": "bad"}
        self.assert_error(self.api("put", "/me/maple-id", payload, token=token), 403)
        payload["wx_code"] = "good"
        self.assert_ok(self.api("put", "/me/maple-id", payload, token=token))
        code = self.request_me_code(token, "BIND_PHONE", owner.phone)
        result = self.assert_ok(self.api("post", "/me/phone/bind-guided",
                                {"phone": owner.phone, "code": code, "confirm_merge": True}, token=token)).data
        self.assertEqual(result["user"]["maple_id"], owner.maple_id)
        self.assertNotIn(owner.account_no, str(result))
