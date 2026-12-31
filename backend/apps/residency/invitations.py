"""邀请只定位申请入口，不授予身份。"""
import base64
import io
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import qrcode
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, RateLimited
from apps.integrations.wechat import get_wechat_client, WeChatError
from apps.core.permissions import IsMember
from apps.core.ratelimit import RateLimiter
from .models import Invitation, Membership, ResidentApplication


def encode_poster(image, *, jpeg):
    stream = io.BytesIO()
    if jpeg:
        image.save(stream, format="JPEG", quality=94, subsampling=0)
    else:
        image.save(stream, format="PNG")
    mime = "jpeg" if jpeg else "png"
    return f"data:image/{mime};base64," + base64.b64encode(stream.getvalue()).decode()


def invitation_image(link, scene):
    if settings.INVITE_MINIAPP_CODE:
        try:
            raw = get_wechat_client().invitation_code(scene)
            with Image.open(io.BytesIO(raw)) as code:
                return code.convert("RGB")
        except (WeChatError, OSError):
            pass  # 微信未发布该页面或服务不可用时保留 Web 二维码。
    return qrcode.make(link, box_size=10, border=4).convert("RGB")


def poster(link, resident, scene, theme=None):
    kind = "resident" if resident else "owner"
    cover = Path(__file__).with_name("covers") / f"{theme or 'bento'}-{kind}.jpg"
    qr = invitation_image(link, scene)
    canvas = Image.new("RGB", (1020, 620 + qr.height), "white")
    with Image.open(cover) as header:
        canvas.paste(header, (0, 0))
    canvas.paste(qr, ((canvas.width - qr.width) // 2, 595))
    return encode_poster(canvas, jpeg=theme is not None)


def active_owners():
    return Membership.objects.filter(ended_at=None, role__in=["OWNER", "HEAD"])


def load_invite(token, lock=False):
    try:
        key = UUID(str(token))
    except ValueError:
        raise ApiError("INVALID_INVITE", "邀请链接不正确", 400)
    rows = Invitation.objects.select_for_update() if lock else Invitation.objects
    invite = rows.filter(pk=key).first()
    if not invite or invite.revoked or not active_owners().filter(pk=invite.membership_id).exists():
        raise ApiError("INVALID_INVITE", "邀请已失效，请联系邀请人重新发送", 410)
    return invite


def check_available(invite):
    if invite.application_id:
        raise ApiError("INVITE_USED", "邀请已使用，请联系邀请人重新发送", 409)
    if invite.expires_at and invite.expires_at <= timezone.now():
        raise ApiError("INVITE_EXPIRED", "邀请已过期，请联系邀请人重新发送", 410)


class InvitationView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        kind = request.data.get("kind")
        if kind not in ("owner", "resident"):
            raise ApiError("INVALID_VALUE", "请选择邀请类型")
        resident = kind == "resident"
        theme = request.data.get("theme")
        if theme is not None and theme not in ("bento", "terminal", "neon"):
            raise ApiError("INVALID_VALUE", "请选择有效的邀请主题")
        if resident and type(request.data.get("unit_id")) is not int:
            raise ApiError("INVALID_VALUE", "请选择邀请关联房屋")
        limit = RateLimiter.hit(f"invite:{request.user.id}", limit=30, window_seconds=60)
        if not limit.allowed:
            raise RateLimited(limit.retry_after)
        with transaction.atomic():
            owners = active_owners().select_for_update().filter(user=request.user)
            if resident:
                owners = owners.filter(unit_id=request.data["unit_id"])
            owner = owners.first()
            if not owner:
                raise ApiError("FORBIDDEN", "仅已认证的产权业主可发出邀请", 403)
            now = timezone.now()
            rows = Invitation.objects.filter(membership=owner, revoked=False, application=None)
            invite = (rows.filter(expires_at__gt=now) if resident else rows.filter(expires_at=None)).first()
            if not invite:
                invite = Invitation.objects.create(membership=owner,
                    expires_at=now + timedelta(hours=24) if resident else None)
        prefix = settings.CONTENT_MEDIA_PATH_PREFIX.removesuffix("/api/v1")
        base = settings.INVITE_WEB_BASE_URL or request.build_absolute_uri(prefix.rstrip("/") + "/")
        link = base.rstrip("/") + "/join#" + invite.token.hex
        return Response({"token": invite.token.hex, "url": link, "expires_at": invite.expires_at,
                         "poster": poster(link, resident, invite.token.hex, theme)})


class InvitationDetailView(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        invite = load_invite(request.data.get("token"))
        if not invite.expires_at:
            return Response({"kind": "owner"})
        if invite.application_id and invite.application.applicant_id == request.user.id:
            return Response({"kind": "resident", "status": invite.application.status})
        check_available(invite)
        unit = invite.membership.unit
        if Membership.objects.filter(user=request.user, unit=unit, ended_at=None).exists():
            return Response({"kind": "resident", "status": "LINKED"})
        if ResidentApplication.objects.filter(applicant=request.user, unit=unit, status="PENDING").exists():
            return Response({"kind": "resident", "status": "PENDING"})
        return Response({"kind": "resident", "unit_id": unit.pk, "specific_part": unit.specific_part})


class RevokeInvitationView(APIView):
    permission_classes = [IsMember]

    @transaction.atomic
    def post(self, request):
        invite = load_invite(request.data.get("token"), lock=True)
        if invite.membership.user_id != request.user.id or not invite.expires_at:
            raise ApiError("FORBIDDEN", "不能撤销该邀请", 403)
        check_available(invite)
        invite.revoked = True
        invite.save(update_fields=["revoked"])
        return Response({"revoked": True})
