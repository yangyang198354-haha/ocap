from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import AuditActor, AuditService
from apps.core.errors import ApiError
from apps.core.models import SystemConfig
from apps.core.permissions import IsAdmin
from .models import PlatformAccount, WechatArticle
from .wx_sync import KEY, DEFAULTS, identity, locked_state, SyncError


class WechatSyncView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        state = SystemConfig.objects.filter(pk=KEY).values_list("value", flat=True).first() or DEFAULTS
        account = PlatformAccount.objects.filter(platform="wechat_mp").first()
        data = {"heartbeat": state.get("heartbeat"), **DEFAULTS, "pending": [], "linked": 0}
        if account and state.get("account") == account.pk:
            data.update({k: state.get(k) for k in (*DEFAULTS, "started", "next")})
            data["running"] = bool(state.get("running"))
            data["stale"] = data["running"] and state["started"] < (
                timezone.now() - timedelta(hours=2)).isoformat()
            links = WechatArticle.objects.filter(source=state.get("source", ""))
            data["linked"] = links.filter(post__isnull=False).count()
            pending = links.filter(post=None, withdrawn=False, decision="").exclude(candidates=[])
            data["pending_count"] = pending.count()
            data["pending"] = list(pending.order_by("-published_at").values(
                "id", "title", "published_at", "candidates")[:30])
        return Response(data, headers={"Cache-Control": "no-store"})

    @transaction.atomic
    def put(self, request):
        body = request.data
        if not isinstance(body, dict):
            raise ApiError("INVALID_VALUE", "同步参数不正确", 400)
        config = locked_state()
        state = config.value
        account = PlatformAccount.objects.filter(platform="wechat_mp").first()
        if not account or account.pk != body.get("account_id"):
            raise ApiError("CONFLICT", "请刷新公众号配置", 409)
        action = body.get("action")
        detail = {"action": action}
        if action == "configure":
            minutes = body.get("minutes")
            enabled, offline = body.get("enabled"), body.get("offline")
            if (type(minutes) is not int or not 1 <= minutes <= 10080
                    or type(enabled) is not bool or type(offline) is not bool):
                raise ApiError("INVALID_VALUE", "频率须为 1 至 10080 的整数分钟，开关须为布尔值", 400)
            if enabled:
                if account.auth_status != "NORMAL":
                    raise ApiError("INVALID_VALUE", "请先配置有效的公众号账户", 400)
                try:
                    source, _ = identity(account)
                except SyncError as exc:
                    raise ApiError("INVALID_VALUE", str(exc), 400) from None
                if state.get("source") != source or state.get("account") != account.pk:
                    state = {**DEFAULTS, "heartbeat": state.get("heartbeat"), "source": source}
                if not state["enabled"]:
                    state["queued"] = True
                elif state["minutes"] != minutes:
                    state["next"] = (timezone.now() + timedelta(minutes=minutes)).isoformat()
            else:
                if state.get("account") != account.pk:
                    state = {**DEFAULTS, "heartbeat": state.get("heartbeat")}
                if state.get("running"):
                    state["logs"] = [{"at": state["started"], "status": "已停止", "counts": {},
                                      "errors": []}, *state["logs"][:49]]
                state.update(queued=False, running="", next=None)
            state.update(enabled=enabled, minutes=minutes, offline=offline, account=account.pk)
            detail.update(enabled=enabled, minutes=minutes, offline=offline)
        elif action in ("run", "resolve"):
            if not state["enabled"] or state.get("account") != account.pk:
                raise ApiError("CONFLICT", "请先启用同步", 409)
            if state.get("running"):
                raise ApiError("CONFLICT", "同步进行中，请稍后再试", 409)
            if action == "resolve":
                if type(body.get("id")) is not int:
                    raise ApiError("INVALID_VALUE", "请选择待确认文章", 400)
                link = WechatArticle.objects.select_for_update().filter(
                    pk=body["id"], source=state["source"], post=None, withdrawn=False, decision="").first()
                decision = str(body.get("decision"))
                if not link or not link.candidates or decision not in ["new", *[str(c["id"]) for c in link.candidates]]:
                    raise ApiError("CONFLICT", "候选文章已变化，请刷新", 409)
                link.decision = decision
                link.save(update_fields=["decision"])
                detail.update(link_id=link.pk, decision=decision)
            state["queued"] = True
        else:
            raise ApiError("INVALID_VALUE", "未知操作", 400)
        config.value = state
        config.updated_by_admin_id = request.user.pk
        config.save()
        AuditService.record(actor=AuditActor("ADMIN", request.user.pk, request.user.username),
                            action="CONTENT_PLATFORM_ACCOUNT_CHANGED", object_type="wechat_sync",
                            object_id=str(account.pk), result="SUCCESS", detail=detail)
        return self.get(request)
