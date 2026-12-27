"""模拟 PNVS 的发送边界，验证从发码到本地核验的完整链路。"""
import json
from importlib.util import find_spec
from types import SimpleNamespace
from unittest import skipUnless
from unittest.mock import Mock, patch

from django.test import override_settings

from apps.accounts.models import User, VerificationCode
from apps.accounts.services import _code_hmac
from apps.core.checks import check_sms_gateway
from apps.integrations.sms import SmsSendError, get_sms_gateway
from tests.support import ApiTestBase, next_account_no, next_phone


@skipUnless(find_spec("alibabacloud_dypnsapi20170525"), "本地精简环境未安装 PNVS SDK")
@override_settings(SMS_GATEWAY_BACKEND="aliyun_pnvs", ALIYUN_ACCESS_KEY_ID="test-id",
                   ALIYUN_ACCESS_KEY_SECRET="test-secret", ALIYUN_SMS_SIGN_NAME="测试签名")
class PnvsSdkTests(ApiTestBase):
    @patch("alibabacloud_dypnsapi20170525.client.Client.call_api")
    def test_sdk_serialization_without_network(self, call_api):
        call_api.return_value = {"body": {"Code": "OK", "Success": True, "RequestId": "test-id"}}
        phone = next_phone()
        get_sms_gateway().send_code(phone, "012345", "BIND_PHONE")
        call_api.assert_called_once()
        params, request, _ = call_api.call_args.args
        self.assertEqual(params.action, "SendSmsVerifyCode")
        self.assertEqual(request.query["PhoneNumber"], phone)
        self.assertEqual(request.query["TemplateCode"], "100004")
        self.assertEqual(request.query["SignName"], "测试签名")
        self.assertEqual(json.loads(request.query["TemplateParam"]), {"code": "012345", "min": "5"})


@override_settings(SMS_GATEWAY_BACKEND="aliyun_pnvs", ALIYUN_ACCESS_KEY_ID="test-id",
                   ALIYUN_ACCESS_KEY_SECRET="test-secret", ALIYUN_SMS_SIGN_NAME="测试签名")
class PnvsTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.client_factory = Mock()
        self.send = self.client_factory.return_value.send_sms_verify_code
        self.send.return_value.body = SimpleNamespace(code="OK", success=True, request_id="test-id")
        sdk = patch("apps.integrations.aliyun_pnvs._load_sdk",
                    return_value=(self.client_factory, SimpleNamespace, SimpleNamespace))
        sdk.start()
        self.addCleanup(sdk.stop)

    def test_bind_uses_locally_generated_code_and_consumes_it(self):
        user = User.objects.create(account_no=next_account_no(), phone=None)
        token, phone = self.token_of(user), next_phone()
        payload = {"purpose": "BIND_PHONE", "target": phone}
        sent = self.api("post", "/me/codes", payload, token=token)
        self.assertEqual(sent.status_code, 202)
        self.assertEqual(sent.data, {"resend_after": 60, "expires_in": 300})
        request = self.send.call_args.args[0]
        self.assertEqual(self.client_factory.call_args.args[0].endpoint, "dypnsapi.aliyuncs.com")
        self.assertEqual(request.phone_number, phone)
        self.assertEqual(request.sign_name, "测试签名")
        self.assertEqual(request.template_code, "100004")
        self.assertFalse(request.return_verify_code)
        params = json.loads(request.template_param)
        self.assertEqual(params["min"], "5")
        code = params["code"]
        self.assertRegex(code, r"^[0-9]{6}$")
        row = VerificationCode.objects.get(target=phone)
        self.assertEqual(row.code_hmac, _code_hmac(phone, "BIND_PHONE", code))
        self.assert_error(self.api("post", "/me/codes", payload, token=token), 429, "CODE_RATE_LIMITED")
        self.assert_ok(self.api("post", "/me/phone/bind", {"phone": phone, "code": code}, token=token))
        row.refresh_from_db()
        user.refresh_from_db()
        self.assertIsNotNone(row.consumed_at)
        self.assertEqual(user.phone, phone)
        self.send.assert_called_once()

    def test_templates_preserve_leading_zero_and_minutes(self):
        with override_settings(ALIYUN_SMS_TEMPLATE_TTL_MINUTES=3):
            for purpose, template in (("LOGIN", "100001"), ("REGISTER", "100001"),
                                      ("CHANGE_PHONE", "100002"), ("MAPLE_CHANGE", "100005"),
                                      ("CANCEL", "100005")):
                with self.subTest(purpose=purpose):
                    get_sms_gateway().send_code(next_phone(), "001234", purpose)
                    req = self.send.call_args.args[0]
                    self.assertEqual(req.template_code, template)
                    self.assertEqual(json.loads(req.template_param), {"code": "001234", "min": "3"})

    def test_unknown_backend_missing_config_and_unknown_purpose_do_not_send(self):
        self.assertEqual(check_sms_gateway(None), [])
        for config in ({"SMS_GATEWAY_BACKEND": "typo"}, {"ALIYUN_ACCESS_KEY_SECRET": ""},
                       {"ALIYUN_SMS_SIGN_NAME": " "}, {"ALIYUN_PNVS_TEMPLATES": {"LOGIN": ""}}):
            with self.subTest(config=config), override_settings(**config):
                self.assertEqual(check_sms_gateway(None)[0].id, "core.E004")
                with self.assertRaises(SmsSendError):
                    get_sms_gateway()
        with self.assertRaises(SmsSendError):
            get_sms_gateway().send_code(next_phone(), "123456", "UNKNOWN")
        self.send.assert_not_called()

    def test_rejected_send_invalidates_code_and_maps_errors(self):
        for provider_code, status, error in (
            ("isv.MOBILE_NUMBER_ILLEGAL", 400, "INVALID_TARGET"),
            ("BUSINESS_LIMIT_CONTROL", 429, "CODE_RATE_LIMITED"),
            ("FUNCTION_NOT_OPENED", 503, "SMS_UNAVAILABLE"),
            ("isv.AMOUNT_NOT_ENOUGH", 503, "SMS_UNAVAILABLE"),
            ("OK", 502, "SMS_SEND_FAILED"),
            ("UNKNOWN", 502, "SMS_SEND_FAILED"),
        ):
            with self.subTest(provider_code=provider_code):
                self.send.return_value.body = SimpleNamespace(code=provider_code, success=False)
                phone = next_phone()
                with self.assertLogs("ocap.sms", level="WARNING") as logs:
                    response = self.api("post", "/auth/codes", {"target": phone, "purpose": "REGISTER"})
                self.assert_error(response, status, error)
                self.assertNotIn(phone, str(logs.output))
                self.assertIsNotNone(VerificationCode.objects.get(target=phone).consumed_at)

    def test_sdk_errors_do_not_expose_provider_details(self):
        limited = Exception("private provider details")
        limited.code = "FREQUENCY_FAIL"
        for exc, status in ((limited, 429), (TimeoutError("private timeout details"), 502)):
            self.send.side_effect = exc
            with self.assertLogs("ocap.sms", level="WARNING") as logs:
                response = self.api("post", "/auth/codes", {"target": next_phone(), "purpose": "LOGIN"})
            self.assertEqual(response.status_code, status)
            self.assertNotIn("private", str(logs.output))
            self.assertNotIn(b"private", response.content)
