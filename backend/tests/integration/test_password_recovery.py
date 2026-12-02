from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from apps.accounts.models import VerificationCode
from tests.support import ApiTestBase


class PasswordRecoveryTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.user, self.token = self.make_user()
        self.user.email = "recovery@example.com"
        self.user.email_state = "UNVERIFIED_REG"
        self.user.password = make_password("Original12345")
        self.user.save()

    def reset(self, code, **extra):
        return self.api("post", "/auth/password/reset", {
            "email": self.user.email, "code": code, "password": "Recovered12345",
            "confirm_password": "Recovered12345", **extra,
        })

    def code(self):
        return self.request_code(self.user.email, "PASSWORD_RESET", "EMAIL")

    def test_registration_email_resets_password_revokes_sessions_and_code(self):
        code = self.code()
        self.assert_ok(self.reset(code), 204)
        self.user.refresh_from_db()
        self.assertTrue(check_password("Recovered12345", self.user.password))
        self.assert_error(self.api("get", "/me", token=self.token), 401)
        self.assert_error(self.reset(code), 400)
        self.assert_ok(self.api("post", "/auth/login/password", {
            "identifier": self.user.phone, "password": "Recovered12345"}))

    def test_wrong_expired_and_mismatched_codes_do_not_change_password(self):
        code = self.code()
        self.assert_error(self.reset("wrong!"), 400)
        self.assertEqual(VerificationCode.objects.get(target=self.user.email).attempts, 1)
        self.assert_error(self.reset(code, confirm_password="different"), 400)
        VerificationCode.objects.filter(target=self.user.email).update(
            expires_at=timezone.now() - timedelta(seconds=1))
        self.assert_error(self.reset(code), 400)
        self.user.refresh_from_db()
        self.assertTrue(check_password("Original12345", self.user.password))

    def test_ambiguous_or_changed_unverified_email_cannot_recover(self):
        self.user.email_state = "UNVERIFIED_CHANGED"
        self.user.save()
        self.assert_error(self.reset(self.code()), 400)

    def test_duplicate_registration_email_cannot_recover(self):
        other, _ = self.make_user()
        other.email = self.user.email
        other.email_state = "UNVERIFIED_REG"
        other.save()
        self.assert_error(self.reset(self.code()), 400)

    def test_verified_email_can_recover(self):
        self.user.email_state = "VERIFIED"
        self.user.verified_email = self.user.email
        self.user.save()
        self.assert_ok(self.reset(self.code()), 204)

    def test_old_email_login_and_code_purpose_are_disabled(self):
        self.assertEqual(self.api("post", "/auth/login/email", {}).status_code, 404)
        self.assert_error(self.api("post", "/auth/codes", {
            "target": self.user.email, "target_type": "EMAIL", "purpose": "EMAIL_LOGIN"}), 400)
