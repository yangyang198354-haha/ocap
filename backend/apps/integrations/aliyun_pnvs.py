"""阿里云号码认证服务。仅下发 OCAP 已生成的验证码，核验仍在本地完成。"""
import json
import logging

from django.conf import settings

from .sms import SmsSendError

logger = logging.getLogger("ocap.sms")


def _send_error(code: str | None) -> SmsSendError:
    # SDK 对 HTTP 4xx 抛异常，业务错误也可能直接出现在响应体中。
    key = str(code or "").removeprefix("isv.").removeprefix("isp.")
    if key in {"FREQUENCY_FAIL", "BUSINESS_LIMIT_CONTROL", "QPS_LIMIT", "DAY_LIMIT_CONTROL",
               "MONTH_LIMIT_CONTROL"} or key.startswith("Throttling"):
        return SmsSendError("RATE_LIMITED", code)
    if key == "MOBILE_NUMBER_ILLEGAL":
        return SmsSendError("INVALID_NUMBER", code)
    if key in {"AMOUNT_NOT_ENOUGH", "INSUFFICIENT_BALANCE", "ACCOUNT_NOT_ENOUGH"}:
        return SmsSendError("QUOTA_OR_BALANCE", code)
    if key in {"INVALID_PARAMETERS", "FUNCTION_NOT_OPENED", "PRODUCT_UNSUBSCRIBE", "PRODUCT_UN_SUBSCRIPT",
               "SMS_SIGNATURE_ILLEGAL", "SMS_TEMPLATE_ILLEGAL", "TEMPLATE_MISSING_PARAMETERS",
               "TEMPLATE_PARAMS_ILLEGAL", "RAM_PERMISSION_DENY", "SignatureDoesNotMatch",
               "ACCOUNT_ABNORMAL"} or key.startswith(("Forbidden", "InvalidAccessKeyId")):
        return SmsSendError("CONFIG", code)
    return SmsSendError("UPSTREAM", code, retryable=True)


def _failure(code: str | None, request_id: str | None = None) -> SmsSendError:
    error = _send_error(code)
    logger.warning("aliyun pnvs failed kind=%s request_id=%s", error.kind, request_id)
    return error


def _load_sdk():
    try:
        from alibabacloud_dypnsapi20170525.client import Client
        from alibabacloud_dypnsapi20170525.models import SendSmsVerifyCodeRequest
        from alibabacloud_tea_openapi.models import Config
    except ImportError as exc:
        raise SmsSendError("CONFIG", "SDK_MISSING") from exc
    return Client, Config, SendSmsVerifyCodeRequest


class AliyunPnvsGateway:
    def __init__(self):
        for name in ("ALIYUN_ACCESS_KEY_ID", "ALIYUN_ACCESS_KEY_SECRET", "ALIYUN_SMS_SIGN_NAME"):
            if not getattr(settings, name).strip():
                raise SmsSendError("CONFIG", name)
        for purpose, template in settings.ALIYUN_PNVS_TEMPLATES.items():
            if not template.strip():
                raise SmsSendError("CONFIG", f"ALIYUN_SMS_TEMPLATE_{purpose}")
        self._client, self._config, self._request = _load_sdk()

    def send_code(self, phone: str, code: str, purpose: str) -> None:
        template = settings.ALIYUN_PNVS_TEMPLATES.get(purpose)
        if not template:
            raise SmsSendError("CONFIG", "UNKNOWN_PURPOSE")
        config = self._config(
            access_key_id=settings.ALIYUN_ACCESS_KEY_ID,
            access_key_secret=settings.ALIYUN_ACCESS_KEY_SECRET,
            endpoint="dypnsapi.aliyuncs.com",
            connect_timeout=3000,
            read_timeout=5000,
        )
        request = self._request(
            phone_number=phone,
            sign_name=settings.ALIYUN_SMS_SIGN_NAME,
            template_code=template,
            template_param=json.dumps({"code": code, "min": str(settings.ALIYUN_SMS_TEMPLATE_TTL_MINUTES)}),
            return_verify_code=False,
        )
        try:
            body = self._client(config).send_sms_verify_code(request).body
        except Exception as exc:
            # SDK 原始异常可能包含请求参数，不向外传递。
            raise _failure(getattr(exc, "code", None)) from None
        request_id = getattr(body, "request_id", None)
        status = getattr(body, "code", None)
        if status != "OK" or getattr(body, "success", None) is not True:
            raise _failure(status, request_id)
        logger.info("aliyun pnvs accepted purpose=%s request_id=%s", purpose, request_id)
