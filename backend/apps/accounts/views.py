"""账号视图（MOD-003）。"""
import logging

from django.conf import settings
from django.db.models import Prefetch, Q
from django.http import HttpResponseRedirect
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.committee.effective import effective_q
from apps.committee.models import Seat
from apps.core.audit import AuditActor, AuditService
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.core.masking import EMAIL_RE, PHONE_RE, mask_email, mask_phone
from apps.core.models import Attachment
from apps.core.permissions import IsAdmin, IsMember
from apps.core.ratelimit import RateLimiter, client_ip
from apps.core.serializers import page_response
from apps.integrations.wechat import WeChatError, get_wechat_client
from apps.residency.models import Membership
from apps.residency.phone_match import PhoneMatchService

from .maple import maple_info
from .directory import real_name_q
from .models import AdminAccount, User
from .services import (
    AccountService, consume_wechat_state, create_login_ticket, create_wechat_state,
    map_wechat_error, verify_login_ticket,
)
from .serializers import AdminAccountSerializer, AdminUserSerializer


def user_brief(user: User) -> dict:
    return {"id": user.id, **maple_info(user), "nickname": user.nickname,
            "avatar_url": user.avatar_url, "status": user.status}


def auth_result(user: User, token: str, *, is_new: bool = False) -> dict:
    # IFC-441：登录响应直接携带 /me 的 profile/identities，前端首帧即可按真实身份渲染，避免游客态二次重排
    from apps.identity.services import IdentityService

    return {"token": token, "user": {**user_brief(user), **IdentityService.me(user)}, "is_new": is_new}


def _check_client(payload) -> str:
    """IFC-268：client 缺省为 web；非字符串或不在 {web, miniapp} → 400。"""
    client = payload.get("client", "web")
    if not isinstance(client, str) or client not in {"web", "miniapp"}:
        raise ApiError("INVALID_VALUE", "client 不合法")
    return client


def _session_kind(payload, *, default: str = "IDLE") -> str:
    client = _check_client(payload)
    if "remember_me" in payload:
        if not isinstance(payload["remember_me"], bool):
            raise ApiError("INVALID_VALUE", "remember_me 须为布尔值")
        return "REMEMBER" if payload["remember_me"] else default
    if client == "miniapp" and SystemConfig.get("session.miniapp_extended"):
        return "EXTENDED"
    return default


MINIAPP_PRIVACY_VERSION = "2027-01-02"


def _check_miniapp_privacy(data):
    if data.get("privacy_agreed") is not True or data.get("privacy_version") != MINIAPP_PRIVACY_VERSION:
        raise ApiError("PRIVACY_CONSENT_REQUIRED", "请阅读并同意《隐私保护指引》")


def _record_miniapp_privacy(request, user):
    AuditService.record(actor=AuditActor(type="MEMBER", id=user.id, label=user.identity_label),
                        action="PRIVACY_ACCEPTED", object_type="User", object_id=str(user.id),
                        result="SUCCESS", detail={"version": MINIAPP_PRIVACY_VERSION,
                        "client": "miniapp"}, ip=client_ip(request))


class CodeRequestView(APIView):
    def post(self, request):
        data = request.data or {}
        target = str(data.get("target", ""))
        target_type = data.get("target_type", "PHONE")
        purpose = data.get("purpose", "")
        if purpose not in {"REGISTER", "LOGIN", "PASSWORD_RESET"}:
            raise ApiError("INVALID_VALUE", "purpose 不合法")
        if purpose == "PASSWORD_RESET" and target_type != "EMAIL":
            raise ApiError("INVALID_VALUE", "找回密码验证码须发往邮箱")
        if purpose != "PASSWORD_RESET" and target_type != "PHONE":
            raise ApiError("INVALID_VALUE", "该用途验证码须发往手机号")
        if purpose == "REGISTER" and User.objects.filter(phone=target).exists():
            raise ApiError("PHONE_ALREADY_REGISTERED", "该手机号已注册", 409)
        result = AccountService.send_code(target=target, target_type=target_type,
                                          purpose=purpose, ip=client_ip(request))
        return Response(result, status=status.HTTP_202_ACCEPTED)


class MeCodeRequestView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        data = request.data or {}
        purpose = data.get("purpose", "")
        if purpose not in {"BIND_PHONE", "CHANGE_PHONE", "CANCEL", "EMAIL_VERIFY", "MAPLE_CHANGE"}:
            raise ApiError("INVALID_VALUE", "purpose 不合法")
        user: User = request.user
        if purpose in {"CANCEL", "MAPLE_CHANGE"}:
            if not user.phone:
                raise ApiError("PHONE_REQUIRED", "请先绑定手机号", 409)
            target, target_type = user.phone, "PHONE"
        elif purpose == "EMAIL_VERIFY":
            target = data.get("target") or user.email
            if not target or target != user.email:
                raise ApiError("EMAIL_MISMATCH", "邮箱与当前填写的邮箱不一致")
            target_type = "EMAIL"
        else:
            target = str(data.get("target", ""))
            target_type = "PHONE"
        result = AccountService.send_code(target=target, target_type=target_type,
                                          purpose=purpose, ip=client_ip(request))
        return Response(result, status=status.HTTP_202_ACCEPTED)


class RegisterView(APIView):
    def post(self, request):
        data = request.data or {}
        phone = str(data.get("phone", ""))
        code = str(data.get("code", ""))
        if not PHONE_RE.match(phone):
            raise ApiError("INVALID_TARGET", "手机号格式不正确")
        if not (len(code) == int(6) and code.isdigit()):
            raise ApiError("CODE_INVALID", "验证码错误")
        if data.get("client") == "miniapp":
            _check_miniapp_privacy(data)
        kind = _session_kind(data)
        user = AccountService.register_by_phone(phone=phone, code=code, email=data.get("email"))
        if data.get("client") == "miniapp":
            _record_miniapp_privacy(request, user)
        token = AccountService.login_session(
            user, session_kind=kind, client=data.get("client", "web"), method="register")
        result = auth_result(user, token, is_new=True)
        # ADR-130：auto_bound 已弃用、恒为空（保留仅为兼容）；改为开启待确认状态，由用户在引导页确认后绑定
        result["auto_bound"] = []
        count = PhoneMatchService.open_prompt(user)
        result["registry_match"] = {"pending": count > 0, "count": count}
        return Response(result, status=status.HTTP_201_CREATED)


class LoginByCodeView(APIView):
    def post(self, request):
        data = request.data or {}
        _check_client(data)
        if data.get("client") == "miniapp":
            _check_miniapp_privacy(data)
        kind = _session_kind(data)
        user = AccountService.login_by_phone_code(phone=str(data.get("phone", "")),
                                                  code=str(data.get("code", "")))
        if data.get("client") == "miniapp":
            _record_miniapp_privacy(request, user)
        token = AccountService.login_session(
            user, session_kind=kind, client=data.get("client", "web"), method="sms")
        return Response(auth_result(user, token))


class LoginByPasswordView(APIView):
    def post(self, request):
        data = request.data or {}
        _check_client(data)
        if data.get("client") == "miniapp":
            _check_miniapp_privacy(data)
        kind = _session_kind(data)
        identifier = str(data.get("identifier", ""))
        password = str(data.get("password", ""))
        if len(identifier) > 32 or len(password) > 128:
            raise ApiError("LOGIN_FAILED", "账号或密码错误；若从未设置过密码，请使用验证码登录")
        user = AccountService.login_by_password(identifier=identifier, password=password)
        if data.get("client") == "miniapp":
            _record_miniapp_privacy(request, user)
        token = AccountService.login_session(
            user, session_kind=kind, client=data.get("client", "web"), method="password")
        return Response(auth_result(user, token))


class PasswordResetView(APIView):
    def post(self, request):
        data = request.data or {}
        AccountService.reset_password_by_email(
            email=str(data.get("email", "")), code=str(data.get("code", "")),
            password=str(data.get("password", "")), confirm=data.get("confirm_password"),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class LogoutView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        AccountService.revoke_current(request.auth)
        return Response(status=status.HTTP_204_NO_CONTENT)


login_logger = logging.getLogger("ocap.auth.miniapp")


class MiniappLoginView(APIView):
    def post(self, request):
        data = request.data or {}
        _check_miniapp_privacy(data)
        kind = _session_kind({**data, "client": "miniapp"})
        code = data.get("code")
        if not isinstance(code, str) or not code.strip() or len(code) > 128:
            login_logger.warning("miniapp_login stage=validate code=WECHAT_CODE_INVALID")
            raise ApiError("WECHAT_CODE_INVALID", "微信登录凭证无效")
        try:
            session = get_wechat_client().miniapp_code2session(code)
        except WeChatError as exc:
            error = map_wechat_error(exc)
            # 微信请求 URL 包含凭证，不能记异常文本或堆栈。
            login_logger.warning("miniapp_login stage=code2session code=%s errcode=%s",
                                 error.code, exc.errcode if isinstance(exc.errcode, int) else "unknown")
            raise error from exc
        user, is_new = AccountService.get_or_create_wechat_user(
            channel="MINIAPP", openid=session.openid, unionid=session.unionid,
        )
        _record_miniapp_privacy(request, user)
        token = AccountService.login_session(
            user, session_kind=kind, client="miniapp", method="wechat")
        return Response(auth_result(user, token, is_new=is_new))


class WebWechatParamsView(APIView):
    def get(self, request):
        appid = settings.WECHAT_WEB_APPID
        redirect_uri = settings.WECHAT_WEB_REDIRECT_URI
        if not appid or not redirect_uri:
            raise ApiError("WECHAT_UNAVAILABLE", "微信服务暂不可用", 503)
        return Response({"appid": appid, "scope": "snsapi_login", "redirect_uri": redirect_uri,
                         "state": create_wechat_state(), "fast_login": 1})


class WebWechatCallbackView(APIView):
    def get(self, request):
        frontend = settings.WECHAT_WEB_FRONTEND_URL
        state = request.query_params.get("state", "")
        code = request.query_params.get("code", "")
        if not state or not consume_wechat_state(state):
            return HttpResponseRedirect(f"{frontend}?error=STATE_INVALID")
        try:
            exchanged = get_wechat_client().web_exchange_code(code)
        except WeChatError as exc:
            return HttpResponseRedirect(f"{frontend}?error={map_wechat_error(exc).code}")
        user, is_new = AccountService.get_or_create_wechat_user(
            channel="WEB", openid=exchanged.openid, unionid=exchanged.unionid,
        )
        if is_new and not user.nickname:
            # REQ-FUNC-016：Web 扫码首次登录取微信昵称；只填空值，不覆盖已有资料
            try:
                # [CODE: backend/apps/integrations/wechat.py:133 web_userinfo]
                info = get_wechat_client().web_userinfo(exchanged.access_token, exchanged.openid)
                if info.nickname:
                    user.nickname = info.nickname[:30]
                    user.save(update_fields=["nickname"])
            except WeChatError:
                pass  # 取昵称失败不影响登录
        # 仅提示前端展示可跳过的首次资料页，登录仍须交换一次性票据。
        guide = "onboarding=1&" if is_new else ""
        return HttpResponseRedirect(f"{frontend}?{guide}ticket={create_login_ticket(user)}")


class WebWechatExchangeView(APIView):
    def post(self, request):
        data = request.data or {}
        user = verify_login_ticket(str(data.get("ticket", "")))
        token = AccountService.login_session(
            user, session_kind=_session_kind(data), client="web", method="wechat")
        return Response(auth_result(user, token))


class PasswordUpdateView(APIView):
    permission_classes = [IsMember]

    def put(self, request):
        data = request.data or {}
        AccountService.set_password(request.user, str(data.get("password", "")),
                                    data.get("password_confirm"), data.get("current_password"))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        return Response(profile_view(request.user))

    def patch(self, request):
        data = request.data or {}
        from django.utils.dateparse import parse_date

        patch = {}
        for key, value in data.items():
            if key == "birthday" and value is not None:
                try:
                    value = parse_date(value)
                except (TypeError, ValueError):  # DEF-025：日期不存在（如 2026-02-30）或非字符串
                    value = None
                if value is None:
                    raise ApiError("INVALID_VALUE", "生日格式不正确")
            if key == "avatar_attachment_id" and value is not None:
                from uuid import UUID

                try:
                    value = UUID(str(value))
                except ValueError as exc:
                    raise ApiError("INVALID_VALUE", "头像附件 id 不合法") from exc
            patch[key] = value
        user = AccountService.update_profile(request.user, patch)
        return Response(profile_view(user))


def profile_view(user: User) -> dict:
    return {
        "id": user.id,
        **maple_info(user),
        "phone": mask_phone(user.phone) if user.phone else None,
        "nickname": user.nickname,
        "avatar_url": user.avatar_url,
        "gender": user.gender,
        "birthday": user.birthday,
        "email": mask_email(user.email) if user.email else None,
        "email_state": user.email_state,
        # MOD-153 / IFC-368/369：签名档、实名开关与本人可见的实名（他人不可见）
        "signature": user.signature or "",
        "real_name_visible": user.real_name_visible,
        "real_name": _own_real_name(user),
        # AC-271-03：资格以有效产权认证为准，不随最高身份（如业委会职务）变化
        "can_show_real_name": AccountService._is_verified_owner(user),
    }


def _own_real_name(user: User) -> str | None:
    """取有效产权认证对应的清册姓名；无则 None（ADR-148 决策，与身份页同一口径）。"""
    from apps.residency.housing import verified_owner_names

    names = verified_owner_names(user)
    return names[-1] if names else None


class ThemePreferenceView(APIView):
    """MOD-023 / IFC-142、IFC-143：仅作用于 request.user，不接受用户 id。"""
    permission_classes = [IsMember]

    def get(self, request):
        return Response({"theme": request.user.theme_key})

    def put(self, request):
        body = request.data if hasattr(request.data, "get") else {}
        user = AccountService.set_theme(request.user, body.get("theme"))
        return Response({"theme": user.theme_key})


class AdminThemePreferenceView(APIView):
    """MOD-068 / IFC-248、IFC-249：管理员账号风格偏好，仅 IsAdmin 可读写。"""
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({"theme": request.user.theme_key})

    def put(self, request):
        body = request.data if hasattr(request.data, "get") else {}
        admin = AccountService.set_admin_theme(request.user, body.get("theme"))
        return Response({"theme": admin.theme_key})


class EmailVerifyView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        data = request.data or {}
        # 前端拿到的邮箱是脱敏值，未传 email 时按本人当前填写的邮箱校验
        email = str(data.get("email") or request.user.email or "")
        AccountService.verify_email(request.user, email, str(data.get("code", "")))
        return Response({"email_state": "VERIFIED"})


class AdminLoginView(APIView):
    def post(self, request):
        data = request.data or {}
        remember = data.get("remember_me") is True
        username = str(data.get("username", ""))
        password = str(data.get("password", ""))
        key = f"pwfail:admin:{username}"
        locked = RateLimiter.is_locked(key)
        if not locked.allowed:
            raise ApiError("LOGIN_LOCKED", "登录失败次数过多，请稍后再试", 429,
                           {"retry_after": locked.retry_after})
        from django.contrib.auth.hashers import check_password

        admin = AdminAccount.objects.filter(username=username, is_active=True).first()
        if admin is None or not check_password(password, admin.password):
            decision = RateLimiter.register_failure(key, limit=5, window_seconds=900, lock_seconds=900)
            AuditService.record(actor=AuditActor("SYSTEM", None, "系统"), action="ADMIN_LOGIN_FAILED",
                                object_type="admin", object_id=username, result="FAILURE",
                                ip=client_ip(request))
            if not decision.allowed:
                raise ApiError("LOGIN_LOCKED", "登录失败次数过多，请稍后再试", 429,
                               {"retry_after": decision.retry_after})
            raise ApiError("LOGIN_FAILED", "账号或密码错误")
        RateLimiter.reset(key)
        token = AccountService.issue_token(admin, session_kind="REMEMBER" if remember else "IDLE")
        AuditService.record(actor=AuditActor("ADMIN", admin.id, admin.username), action="ADMIN_LOGIN",
                            object_type="admin", object_id=str(admin.id), result="SUCCESS",
                            ip=client_ip(request))
        return Response({"token": token, "admin": {"id": admin.id, "username": admin.username}})


class AdminAccountListCreateView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return page_response(AdminAccount.objects.order_by("id"), request, AdminAccountSerializer)

    def post(self, request):
        data = request.data or {}
        username = str(data.get("username", ""))
        import re

        if not re.match(r"^[A-Za-z0-9_-]{3,32}$", username):
            raise ApiError("INVALID_VALUE", "用户名须为 3~32 位字母数字_-")
        if AdminAccount.objects.filter(username=username).exists():
            raise ApiError("USERNAME_TAKEN", "用户名已存在", 409)
        from .services import validate_password

        validate_password(str(data.get("password", "")))
        from django.contrib.auth.hashers import make_password

        admin = AdminAccount.objects.create(username=username,
                                            password=make_password(str(data.get("password", ""))),
                                            created_by_admin_id=request.user.id)
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="ADMIN_CREATED", object_type="admin", object_id=str(admin.id),
                            result="SUCCESS")
        return Response({"id": admin.id, "username": admin.username, "is_active": admin.is_active,
                         "created_at": admin.created_at}, status=status.HTTP_201_CREATED)


class AdminPasswordResetView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, admin_id: int):
        if int(admin_id) == request.user.id:
            raise ApiError("CANNOT_RESET_SELF", "不能重置自己的密码")
        admin = AdminAccount.objects.filter(id=admin_id).first()
        if admin is None:
            raise ApiError("NOT_FOUND", "管理员不存在", 404)
        from django.contrib.auth.hashers import make_password

        from .services import validate_password

        password = str((request.data or {}).get("password", ""))
        validate_password(password)
        admin.password = make_password(password)
        admin.save(update_fields=["password"])
        from .models import AuthToken

        AuthToken.objects.filter(admin=admin).delete()
        AuditService.record(actor=AuditActor("ADMIN", request.user.id, request.user.username),
                            action="ADMIN_PASSWORD_RESET", object_type="admin",
                            object_id=str(admin.id), result="SUCCESS")
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminUserListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        q = request.query_params.get("q", "")[:32]
        qs = User.objects.prefetch_related(
            Prefetch(
                "memberships",
                queryset=Membership.objects.filter(ended_at__isnull=True)
                .select_related("unit").prefetch_related("unit__owners__phones"),
            ),
            Prefetch(
                "seats",
                queryset=Seat.objects.filter(effective_q(timezone.localdate())),
            ),
        )
        user_status = request.query_params.get("status")
        if user_status:
            if user_status not in {"ACTIVE", "CANCELLED"}:
                raise ApiError("INVALID_VALUE", "账号状态不合法")
            qs = qs.filter(status=user_status)
        if q:
            condition = Q(account_no__icontains=q) | Q(nickname__icontains=q)
            if q.startswith("用户#") and q[3:].isdigit() and len(q) <= 21:
                condition |= Q(pk=int(q[3:]))
            if PHONE_RE.match(q):
                condition |= Q(phone=q)
            elif q.isdigit() and len(q) == 4:
                condition |= Q(phone__endswith=q)
            condition |= real_name_q(q)
            qs = qs.filter(condition)
        return page_response(qs.order_by("id"), request, AdminUserSerializer)


_ = (EMAIL_RE, Attachment)
