from datetime import timedelta

from django.contrib.auth.hashers import make_password
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts.models import AuthToken
from apps.accounts.services import AccountService, _sha256
from apps.accounts.views import MINIAPP_PRIVACY_VERSION
from apps.core.models import AuditLog
from apps.integrations.fakes import FakeWeChatClient
from apps.integrations.wechat import set_wechat_client
from tests.support import ApiTestBase


class MiniappPrivacyTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        set_wechat_client(FakeWeChatClient())
        self.addCleanup(set_wechat_client, None)
        self.user, _ = self.make_user()
        self.user.password = make_password("Ocap2026pass")
        self.user.save()

    def payload(self, remember=False):
        return {"client": "miniapp", "remember_me": remember, "privacy_agreed": True,
                "privacy_version": MINIAPP_PRIVACY_VERSION}

    def test_all_login_methods_require_current_explicit_consent(self):
        for endpoint in ("/auth/login/code", "/auth/login/password", "/auth/wechat/miniapp"):
            for extra in ({}, {"privacy_agreed": False}, {"privacy_agreed": "true"},
                          {"privacy_agreed": True, "privacy_version": "old"}):
                with self.subTest(endpoint=endpoint, extra=extra):
                    response = self.api("post", endpoint, {"client": "miniapp", **extra})
                    self.assert_error(response, 400, "PRIVACY_CONSENT_REQUIRED")
                    self.assertEqual(response.data["message"], "请先阅读并同意《隐私保护》")
        self.assertFalse(AuditLog.objects.filter(action="PRIVACY_ACCEPTED").exists())

    def test_three_methods_remember_15_days_and_record_consent(self):
        code = self.request_code(self.user.phone, "LOGIN")
        for path, credentials in (
            ("/auth/login/code", {"phone": self.user.phone, "code": code}),
            ("/auth/login/password", {"identifier": self.user.phone, "password": "Ocap2026pass"}),
            ("/auth/wechat/miniapp", {"code": "privacy-wx-user"}),
        ):
            with self.subTest(path=path):
                result = self.assert_ok(self.api("post", path, {**credentials, **self.payload(True)}))
                token = result.data["token"]
                row = AuthToken.objects.get(key_hash=_sha256(token))
                self.assertEqual(row.session_kind, "REMEMBER")
                deadline = row.created_at + timedelta(days=15)
                AccountService.authenticate_token(token, now=deadline - timedelta(seconds=1))
                with self.assertRaises(AuthenticationFailed):
                    AccountService.authenticate_token(token, now=deadline)
                self.assertTrue(AuditLog.objects.filter(action="PRIVACY_ACCEPTED",
                    actor_id=result.data["user"]["id"], detail__version=MINIAPP_PRIVACY_VERSION).exists())

    def test_unchecked_uses_normal_session_and_logout_revokes_remembered_token(self):
        credentials = {"identifier": self.user.phone, "password": "Ocap2026pass"}
        result = self.assert_ok(self.api("post", "/auth/login/password", {**credentials, **self.payload()}))
        row = AuthToken.objects.get(key_hash=_sha256(result.data["token"]))
        self.assertEqual(row.session_kind, "IDLE")
        with self.assertRaises(AuthenticationFailed):
            AccountService.authenticate_token(result.data["token"], now=row.last_active_at + timedelta(minutes=31))
        remembered = self.assert_ok(self.api("post", "/auth/login/password",
            {**credentials, **self.payload(True)})).data["token"]
        self.assert_ok(self.api("post", "/auth/logout", token=remembered), 204)
        self.assert_error(self.api("get", "/me", token=remembered), 401)
