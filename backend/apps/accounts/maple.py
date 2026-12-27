"""本人红枫号。已更名的旧值保留，防止其他人冒用。"""
import re
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, RateLimited
from apps.core.permissions import IsMember
from apps.core.ratelimit import RateLimiter
from apps.integrations.wechat import WeChatError, get_wechat_client

from .models import RetiredMapleId, User, VerificationCode, WeChatIdentity
from .services import AccountService, map_wechat_error


def maple_info(user):
    until = user.maple_changed_at and user.maple_changed_at + timedelta(days=180)
    return {"maple_id": user.maple_id, "has_password": bool(user.password),
            "maple_edit_after": until.isoformat() if until else None}


def available(value):
    return not (value in {"system", "official", "hongfeng", "administrator"}
                or value.startswith("admin") or User.objects.filter(maple_id=value).exists()
                or RetiredMapleId.objects.filter(pk=value).exists())


def validate(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{5,19}", value.strip()):
        raise ApiError("INVALID_VALUE", "红枫号须为 6～20 位，以字母开头，只含字母、数字、下划线和短横线")
    return value.strip().lower()


class MapleView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        limit = RateLimiter.hit(f"maple:{request.user.pk}", limit=60, window_seconds=60)
        if not limit.allowed:
            raise RateLimited(limit.retry_after)
        value = validate(request.query_params.get("maple_id"))
        return Response({"available": available(value)})

    def put(self, request):
        value = validate(request.data.get("maple_id"))
        phone = request.user.phone
        openid = None
        if not phone:
            code = request.data.get("wx_code")
            if not isinstance(code, str) or not code.strip() or len(code) > 128:
                raise ApiError("WECHAT_REQUIRED", "请重新验证微信身份")
            try:
                openid = get_wechat_client().miniapp_code2session(code).openid
            except WeChatError as exc:
                raise map_wechat_error(exc) from exc
        error = None
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                if user.status != "ACTIVE" or user.phone != phone:
                    raise ApiError("ACCOUNT_CHANGED", "账号状态已变化，请重新登录", 409)
                if user.maple_changed_at and user.maple_changed_at + timedelta(days=180) > timezone.now():
                    raise ApiError("MAPLE_LOCKED", "修改红枫号后 180 天内不能再次修改", 409)
                if not available(value):
                    raise ApiError("MAPLE_TAKEN", "该红枫号不可用", 409)
                if phone:
                    list(VerificationCode.objects.select_for_update().filter(
                        target=phone, purpose="MAPLE_CHANGE").order_by("pk"))
                    try:
                        AccountService.verify_code(target=phone, purpose="MAPLE_CHANGE",
                                                   code=str(request.data.get("code", "")))
                    except ApiError as exc:
                        error = exc  # 事务提交验证码错误次数
                elif not openid or not WeChatIdentity.objects.filter(
                        channel="MINIAPP", user=user, openid=openid).exists():
                    raise ApiError("WECHAT_MISMATCH", "请使用当前账号绑定的微信验证", 403)
                if not error:
                    RetiredMapleId.objects.create(value=user.maple_id)
                    user.maple_id = value
                    user.maple_changed_at = timezone.now()
                    user.save(update_fields=["maple_id", "maple_changed_at"])
        except IntegrityError as exc:
            raise ApiError("MAPLE_TAKEN", "该红枫号不可用", 409) from exc
        if error:
            raise error
        return Response(maple_info(user))
