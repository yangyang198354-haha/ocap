"""PHASE_08 集成测试：认证、账号与个人信息。"""
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts.models import AuthToken
from apps.accounts.services import AccountService, _sha256
from apps.integrations.wechat import WeChatError
from tests.support import ApiTestBase, next_phone


class RegistrationAndLoginTests(ApiTestBase):
    def test_register_with_sms_code(self):
        phone = next_phone()
        code = self.request_code(phone, "REGISTER")
        resp = self.api("post", "/auth/register", {"phone": phone, "code": code})
        self.assert_ok(resp, 201)
        self.assertEqual(resp.data["user"]["status"], "ACTIVE")
        self.assertTrue(resp.data["token"])
        me = self.api("get", "/me", token=resp.data["token"])
        self.assert_ok(me)
        self.assertIn("游客", me.data["identities"]["labels"])

    def test_duplicate_phone_returns_409(self):
        user, _ = self.make_user()
        resp = self.api("post", "/auth/codes", {"target": user.phone, "target_type": "PHONE",
                                                "purpose": "REGISTER"})
        self.assert_error(resp, 409, "PHONE_ALREADY_REGISTERED")

    def test_wrong_code_then_locked(self):
        phone = next_phone()
        self.request_code(phone, "REGISTER")
        for _ in range(5):
            resp = self.api("post", "/auth/register", {"phone": phone, "code": "000000"})
            self.assertIn(resp.status_code, (400, 429))
        resp = self.api("post", "/auth/register", {"phone": phone, "code": "000000"})
        self.assert_error(resp, 429, "CODE_LOCKED")

    def test_code_resend_rate_limited(self):
        phone = next_phone()
        self.request_code(phone, "REGISTER")
        resp = self.api("post", "/auth/codes", {"target": phone, "target_type": "PHONE",
                                                "purpose": "REGISTER"})
        self.assert_error(resp, 429, "CODE_RATE_LIMITED")

    def test_login_by_code(self):
        user, _ = self.make_user()
        resp = self.login_code(user.phone)
        self.assert_ok(resp)
        self.assertTrue(resp.data["token"])

    def test_login_by_password_and_lockout(self):
        user, token = self.make_user()
        password = "Ocap2026pass"
        resp = self.api("put", "/me/password", {"password": password,
                                                "password_confirm": password}, token=token)
        self.assert_ok(resp, 204)
        for _ in range(4):
            resp = self.api("post", "/auth/login/password",
                            {"identifier": user.account_no, "password": "Wrong0000"})
            self.assertEqual(resp.status_code, 400, resp.content)
        resp = self.api("post", "/auth/login/password",
                        {"identifier": user.account_no, "password": "Wrong0000"})
        self.assert_error(resp, 429, "LOGIN_LOCKED")
        resp = self.api("post", "/auth/login/password",
                        {"identifier": user.account_no, "password": password})
        self.assert_error(resp, 429, "LOGIN_LOCKED")

    def test_login_by_password_after_set(self):
        user, token = self.make_user()
        password = "Ocap2026pass"
        self.assert_ok(self.api("put", "/me/password", {"password": password,
                                                        "password_confirm": password}, token=token), 204)
        resp = self.api("post", "/auth/login/password",
                        {"identifier": user.account_no, "password": password})
        self.assert_ok(resp)
        self.assertTrue(resp.data["token"])

    def test_web_remember_me_lasts_15_days_for_code_and_password(self):
        user, token = self.make_user()
        password = "Ocap2026pass"
        self.assert_ok(self.api("put", "/me/password", {"password": password,
                                                        "password_confirm": password}, token=token), 204)
        code = self.request_code(user.phone, "LOGIN")
        for mode, credentials in (
            ("code", {"phone": user.phone, "code": code}),
            ("password", {"identifier": user.phone, "password": password}),
        ):
            with self.subTest(mode=mode):
                login = self.api("post", f"/auth/login/{mode}", {**credentials, "remember_me": True})
                remembered = self.assert_ok(login).data["token"]
                row = AuthToken.objects.get(key_hash=_sha256(remembered))
                self.assertEqual(row.session_kind, "REMEMBER")
                deadline = row.created_at + timedelta(days=15)
                self.assertEqual(AccountService.authenticate_token(remembered, now=deadline - timedelta(seconds=1)), user)
                with self.assertRaises(AuthenticationFailed):
                    AccountService.authenticate_token(remembered, now=deadline)

    def test_logout_revokes_token(self):
        _, token, _ = self.register()
        self.assert_ok(self.api("post", "/auth/logout", token=token), 204)
        self.assert_error(self.api("get", "/me", token=token), 401)

    def test_miniapp_login_failure_log_excludes_credentials(self):
        payload = {"privacy_agreed": True, "privacy_version": "2026-12-02", "code": "private-code"}
        with patch("apps.accounts.views.get_wechat_client") as client:
            exchange = client.return_value.miniapp_code2session
            exchange.side_effect = WeChatError("INVALID_CODE", 40029, "secret-url")
            with self.assertLogs("ocap.auth.miniapp", level="WARNING") as logs:
                resp = self.api("post", "/auth/wechat/miniapp", payload)
                self.assert_error(resp, 400, "WECHAT_CODE_INVALID")
                resp = self.api("post", "/auth/wechat/miniapp", {**payload, "code": None})
                self.assert_error(resp, 400, "WECHAT_CODE_INVALID")
            exchange.assert_called_once_with("private-code")
            self.assertEqual(logs.records[0].getMessage(),
                             "miniapp_login stage=code2session code=WECHAT_CODE_INVALID errcode=40029")
            self.assertEqual(logs.records[1].getMessage(), "miniapp_login stage=validate code=WECHAT_CODE_INVALID")

    def test_miniapp_login_unavailable_without_sdk(self):
        resp = self.api("post", "/auth/wechat/miniapp", {"privacy_agreed": True, "privacy_version": "2026-12-02", "code": "mock-mini-001"})
        self.assert_error(resp, 503, "WECHAT_UNAVAILABLE")


class ProfileTests(ApiTestBase):
    def test_edit_profile_and_forbidden_field(self):
        _, token, _ = self.register()
        resp = self.api("patch", "/me/profile", {"nickname": "业主甲"}, token=token)
        self.assert_ok(resp)
        self.assertEqual(resp.data["nickname"], "业主甲")
        resp = self.api("patch", "/me/profile", {"identity_label": "主任"}, token=token)
        self.assert_error(resp, 400, "FIELD_NOT_EDITABLE")

    def test_nickname_length_validated(self):
        _, token, _ = self.register()
        resp = self.api("patch", "/me/profile", {"nickname": "x" * 31}, token=token)
        self.assert_error(resp, 400, "INVALID_VALUE")

    def test_avatar_upload_and_reject_bad_type(self):
        _, token, _ = self.register()
        from django.core.files.uploadedfile import SimpleUploadedFile

        good = SimpleUploadedFile("avatar.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32,
                                  content_type="image/png")
        resp = self.upload("/attachments", {"purpose": "AVATAR", "file": good}, token=token)
        self.assert_ok(resp, 201)
        bad = SimpleUploadedFile("avatar.exe", b"MZ", content_type="application/octet-stream")
        resp = self.upload("/attachments", {"purpose": "AVATAR", "file": bad}, token=token)
        self.assert_error(resp, 400)

    def test_email_verify_and_recover_password(self):
        user, token, _ = self.register(email="owner@example.com")
        code = self.request_me_code(token, "EMAIL_VERIFY")
        resp = self.api("post", "/me/email/verify", {"email": "owner@example.com", "code": code},
                        token=token)
        self.assert_ok(resp)
        from apps.core.models import RateLimit

        RateLimit.objects.filter(key__contains="owner@example.com").delete()
        resp = self.api("post", "/auth/codes", {"target": "owner@example.com",
                                                "target_type": "EMAIL", "purpose": "PASSWORD_RESET"})
        self.assert_ok(resp, 202)
        self.assertEqual(mail.outbox[-1].subject, "赛博红枫 · 找回密码")
        body = mail.outbox[-1].body
        import re

        email_code = re.search(r"(\d{6})", body).group(1)
        resp = self.api("post", "/auth/password/reset", {"email": "owner@example.com", "code": email_code,
                        "password": "Recovered12345", "confirm_password": "Recovered12345"})
        self.assert_ok(resp, 204)

    def test_cancel_account_requires_code(self):
        user, token = self.make_user()
        code = self.request_me_code(token, "CANCEL")
        resp = self.api("post", "/me/cancel", {"phone": user.phone, "code": code}, token=token)
        self.assert_ok(resp, 204)
        self.assert_error(self.api("get", "/me", token=token), 401)


class AdminAuthTests(ApiTestBase):
    def test_admin_login_and_audit(self):
        admin, _ = self.make_admin(username="boss")
        resp = self.api("post", "/admin/auth/login", {"username": "boss", "password": "Admin12345"})
        self.assert_ok(resp)
        token = resp.data["token"]
        resp = self.api("get", "/admin/audit-logs", token=token)
        self.assert_ok(resp)

    def test_admin_login_wrong_password(self):
        self.make_admin(username="boss2")
        resp = self.api("post", "/admin/auth/login", {"username": "boss2", "password": "bad"})
        self.assertEqual(resp.status_code, 400, resp.content)

    def test_admin_remember_me_issues_fifteen_day_session(self):
        self.make_admin(username="boss3")
        resp = self.api("post", "/admin/auth/login",
                        {"username": "boss3", "password": "Admin12345", "remember_me": True})
        self.assert_ok(resp)
        from apps.accounts.models import AuthToken
        from apps.core.config import SystemConfig
        row = AuthToken.objects.get(session_kind="REMEMBER", admin__username="boss3")
        self.assertIsNotNone(row.admin)
        self.assertEqual(int(SystemConfig.get("session.remember_seconds")), 15 * 24 * 3600)
        self.assert_ok(self.api("get", "/admin/audit-logs", token=resp.data["token"]))

    def test_admin_remember_token_expires_after_fifteen_days(self):
        self.make_admin(username="boss4")
        resp = self.api("post", "/admin/auth/login",
                        {"username": "boss4", "password": "Admin12345", "remember_me": True})
        token = resp.data["token"]
        from datetime import timedelta
        from django.utils import timezone
        from apps.accounts.models import AuthToken
        rows = AuthToken.objects.filter(principal="ADMIN", admin__username="boss4")
        rows.update(created_at=timezone.now() - timedelta(days=14))
        self.assert_ok(self.api("get", "/admin/audit-logs", token=token))
        rows.update(created_at=timezone.now() - timedelta(days=16))
        self.assert_error(self.api("get", "/admin/audit-logs", token=token), 401)

    def test_member_token_cannot_call_admin(self):
        _, token, _ = self.register()
        resp = self.api("get", "/admin/audit-logs", token=token)
        self.assert_error(resp, 403)
