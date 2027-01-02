from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed

from apps.accounts.models import AuthToken, LoginEvent
from apps.accounts.services import AccountService, create_login_ticket
from apps.identity.services import IdentityService
from apps.integrations.fakes import FakeWeChatClient
from tests.support import ApiTestBase, next_phone


MINI = {"client": "miniapp", "privacy_agreed": True, "privacy_version": "2027-01-02"}


class LoginActivityTests(ApiTestBase):
    def check_login(self, user, count, client, method):
        user.refresh_from_db()
        self.assertEqual((user.login_count, user.last_login_client, user.last_login_method),
                         (count, client, method))
        self.assertEqual(user.login_events.count(), count)
        event = user.login_events.latest("pk")
        self.assertEqual((event.occurred_at, event.client, event.method), (user.last_login_at, client, method))
        self.assertGreaterEqual(user.last_login_at, user.created_at)
        self.assertEqual(user.last_login_at, user.last_active_at)

    def test_registration_and_password_across_clients(self):
        for options in ({}, MINI):
            phone = next_phone()
            result = self.assert_ok(self.api("post", "/auth/register", {
                **options, "phone": phone, "code": self.request_code(phone)
            }), 201).data
            user = self.user_of(result["token"])
            created = user.created_at
            self.check_login(user, 1, options.get("client", "web"), "register")
            AccountService.set_password(user, "Activity123", "Activity123")
            for n, (client, identifier) in enumerate((({}, phone), (MINI, user.maple_id)), 2):
                data = {**client, "identifier": identifier, "password": "Activity123"}
                self.assert_ok(self.api("post", "/auth/login/password", data))
                self.check_login(user, n, client.get("client", "web"), "password")
            last = user.last_login_at
            self.assert_error(self.api("post", "/auth/login/password", {**data, "password": "bad"}), 400)
            user.refresh_from_db()
            self.assertEqual((user.created_at, user.last_login_at, user.login_count), (created, last, 3))
            self.assertEqual(user.login_events.count(), 3)

    def test_existing_total_survives_login_and_logout_without_fabricated_events(self):
        user, _ = self.make_user()
        user.login_count = 77
        user.save(update_fields=["login_count"])
        for client, method in [("web", "password"), ("miniapp", "wechat")]:
            key = AccountService.login_session(user, session_kind="IDLE", client=client, method=method)
            AccountService.revoke_current(key)
        user.refresh_from_db()
        self.assertEqual(user.login_count, 79)
        self.assertEqual(list(user.login_events.order_by("pk").values_list("client", "method")),
                         [("web", "password"), ("miniapp", "wechat")])

    def test_merge_keeps_login_history_with_original_account(self):
        primary, _ = self.make_user()
        secondary, _ = self.make_user()
        AccountService.login_session(secondary, session_kind="IDLE", client="miniapp", method="wechat")
        IdentityService.merge_accounts(primary, secondary)
        AccountService.issue_token(primary)
        for user, count in [(primary, 0), (secondary, 1)]:
            user.refresh_from_db()
            self.assertEqual((user.login_count, user.login_events.count()), (count, count))

    def test_failed_event_write_cannot_issue_an_uncounted_session(self):
        user, _ = self.make_user()
        before = AuthToken.objects.filter(user=user).count()
        with patch.object(LoginEvent.objects, "create", side_effect=RuntimeError("write failed")):
            with self.assertRaises(RuntimeError):
                AccountService.login_session(user, session_kind="IDLE", client="web", method="sms")
        user.refresh_from_db()
        self.assertEqual(AuthToken.objects.filter(user=user).count(), before)
        self.assertEqual(user.login_count, 0)
        self.assertFalse(user.login_events.exists())

    def test_phone_code_login(self):
        for options in ({}, MINI):
            user, _ = self.make_user()
            payload = {**options, "phone": user.phone, "code": self.request_code(user.phone, "LOGIN")}
            self.assert_ok(self.api("post", "/auth/login/code", payload))
            self.check_login(user, 1, options.get("client", "web"), "sms")

    @patch("apps.accounts.views.get_wechat_client", FakeWeChatClient)
    def test_wechat_login_repeat_and_web_ticket(self):
        for n in (1, 2):
            reply = self.assert_ok(self.api("post", "/auth/wechat/miniapp", {**MINI, "code": "repeat"}))
            user = self.user_of(reply.data["token"])
            self.check_login(user, n, "miniapp", "wechat")
        ticket = {"ticket": create_login_ticket(user)}
        self.assert_ok(self.api("post", "/auth/wechat/web/exchange", ticket))
        self.assert_error(self.api("post", "/auth/wechat/web/exchange", ticket), 400)
        self.check_login(user, 3, "web", "wechat")

    def test_activity_shared_across_session_types_and_renewal_not_counted(self):
        user, _ = self.make_user()
        token = AccountService.login_session(user, session_kind="REMEMBER", client="web", method="sms")
        user.refresh_from_db()
        login = user.last_login_at
        for ix, kind in enumerate(("REMEMBER", "EXTENDED", "IDLE")):
            key = AccountService.issue_token(user, session_kind=kind)
            start = login + timedelta(minutes=5 * ix)
            AccountService.authenticate_token(key, now=start + timedelta(seconds=299))
            user.refresh_from_db()
            self.assertEqual(user.last_active_at, start)
            AccountService.authenticate_token(token, now=start + timedelta(minutes=5))
            user.refresh_from_db()
            self.assertEqual(user.last_active_at, start + timedelta(minutes=5))
        with self.assertRaises(AuthenticationFailed):
            AccountService.authenticate_token(token, now=login + timedelta(days=16))
        user.refresh_from_db()
        self.assertEqual((user.login_count, user.last_login_at, user.last_active_at),
                         (1, login, login + timedelta(minutes=15)))
        self.assertEqual(user.login_events.count(), 1)

    def test_admin_filter_and_member_visibility(self):
        _, admin_token = self.make_admin()
        user, _ = self.make_user()
        other, _ = self.make_user()
        AccountService.tombstone(other)
        token = AccountService.login_session(user, session_kind="IDLE", client="miniapp", method="wechat")
        self.assertNotIn("login_count", self.api("get", "/me", token=token).data["profile"])
        self.assert_error(self.api("get", "/admin/users", token=token), 403)
        for status, target in (("ACTIVE", user), ("CANCELLED", other)):
            rows = self.assert_ok(self.api("get", "/admin/users", {"status": status}, token=admin_token)).data["results"]
            self.assertEqual([r["id"] for r in rows], [target.id])
            self.assertNotIn("login_history_partial", rows[0])
            if status == "ACTIVE":
                self.assertEqual(rows[0]["login_count"], 1)
                for field in ("created_at", "last_login_at", "last_active_at"):
                    self.assertTrue(rows[0][field])
        self.assert_error(self.api("get", "/admin/users", {"status": "INVALID"}, token=admin_token), 400)
