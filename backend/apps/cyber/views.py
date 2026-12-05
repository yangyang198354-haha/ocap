"""MOD-401: qualified question APIs; only persisted protected events stream."""
import json
import time
from datetime import timedelta

from django.db import transaction, close_old_connections
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, NotFound
from apps.core.permissions import IsMember, IsAdmin
from .conf import NOTICE, NOTICE_VERSION, MAX_QUEUED
from .models import CyberEvent, CyberJob, CyberQuestion, CyberRisk
from .permissions import require_eligible, eligible


def page_args(request):
    try:
        page, size = int(request.query_params.get("page", 1)), int(request.query_params.get("page_size", 20))
        if page < 1 or not 1 <= size <= 100:
            raise ValueError()
        return page, size
    except (TypeError, ValueError):
        raise ApiError("INVALID_PAGE", "分页参数不合法") from None


def document_out(row):
    return {key: getattr(row, key) for key in ("id", "revision", "title", "kind", "state", "error_code", "source_date")}


def save_upload(upload, kind):
    import os
    import uuid
    from pathlib import Path
    from django.conf import settings
    from .conf import MAX_FILE_BYTES
    if upload is None or upload.size > MAX_FILE_BYTES:
        raise ApiError("FILE_LIMIT", "请选择不超过10MiB的文件", 413)
    prefix = upload.read(16)
    upload.seek(0)
    suffix = Path(upload.name).suffix.lower()
    valid = (suffix == ".pdf" and prefix.startswith(b"%PDF-")) or (suffix == ".docx" and prefix.startswith(b"PK")) or (suffix == ".png" and prefix.startswith(b"\x89PNG\r\n\x1a\n")) or (suffix in (".jpg", ".jpeg") and prefix.startswith(b"\xff\xd8\xff"))
    if not valid or kind == "CASE" and suffix != ".pdf":
        raise ApiError("FILE_INVALID", "文件格式不合法；案件仅支持PDF")
    root = Path(os.environ.get("CYBER_PRIVATE_ROOT", str(settings.BASE_DIR / "var" / "cyber-private")))
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = root / (str(uuid.uuid4()) + suffix)
    try:
        with target.open("xb") as stream:
            total = 0
            for part in upload.chunks():
                total += len(part)
                if total > MAX_FILE_BYTES:
                    raise ApiError("FILE_LIMIT", "文件超过10MiB", 413)
                stream.write(part)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return str(target)


class Documents(APIView):
    permission_classes = [IsAdmin]

    def handle_exception(self, exc):
        pending = getattr(self, "pending_upload", None)
        if pending:
            from pathlib import Path
            Path(pending).unlink(missing_ok=True)
        return super().handle_exception(exc)

    def get(self, request, document_id=None):
        from .models import CyberDocument
        rows = CyberDocument.objects.order_by("-pk")
        if document_id:
            row = rows.filter(pk=document_id).first()
            if row is None:
                raise NotFound()
            return Response(document_out(row))
        page, size = page_args(request)
        return Response({"count": rows.count(), "results": [document_out(row) for row in rows[(page - 1) * size:page * size]], "page": page, "page_size": size})

    def post(self, request):
        from .models import CyberDocument
        from datetime import date
        title, kind = request.data.get("title"), request.data.get("kind")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or kind not in ("GENERAL", "CASE", "LAW"):
            raise ApiError("DOCUMENT_INVALID", "标题或分类不合法")
        try:
            source_date = date.fromisoformat(request.data["source_date"]) if request.data.get("source_date") else None
        except (ValueError, TypeError):
            raise ApiError("DATE_INVALID", "资料日期不合法") from None
        private_path = save_upload(request.FILES.get("file"), kind)
        try:
            with transaction.atomic():
                from .jobs import capacity_lock
                capacity_lock()
                if CyberJob.objects.filter(state="QUEUED").count() >= MAX_QUEUED:
                    raise ApiError("CYBER_CAPACITY", "任务队列已满", 429)
                row = CyberDocument.objects.create(title=title.strip(), kind=kind, source_date=source_date, private_path=private_path)
                CyberJob.objects.create(kind="INGEST", object_id=str(row.pk), revision=row.revision)
        except Exception:
            from pathlib import Path
            Path(private_path).unlink(missing_ok=True)
            raise
        return Response(document_out(row), status=202)

    def patch(self, request, document_id):
        from .models import CyberDocument
        from datetime import date
        with transaction.atomic():
            from .jobs import capacity_lock
            capacity_lock()
            row = CyberDocument.objects.select_for_update().filter(pk=document_id).first()
            if not row:
                raise NotFound()
            try:
                revision = int(request.data.get("expected_revision"))
            except (ValueError, TypeError):
                raise ApiError("REVISION_REQUIRED", "请提供预期版本") from None
            if revision != row.revision or row.state == "DELETED":
                raise ApiError("REVISION_CONFLICT", "版本已变化", 409)
            title, kind = request.data.get("title", row.title), request.data.get("kind", row.kind)
            if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or kind not in ("GENERAL", "CASE", "LAW"):
                raise ApiError("DOCUMENT_INVALID", "标题或分类不合法")
            try:
                source_date = request.data.get("source_date", row.source_date)
                if isinstance(source_date, str):
                    source_date = date.fromisoformat(source_date) if source_date else None
            except ValueError:
                raise ApiError("DATE_INVALID", "资料日期不合法") from None
            old_path = row.private_path
            if CyberJob.objects.filter(state="QUEUED").count() >= MAX_QUEUED:
                raise ApiError("CYBER_CAPACITY", "任务队列已满", 429)
            new_path = save_upload(request.FILES["file"], kind) if "file" in request.FILES else old_path
            self.pending_upload = new_path if new_path != old_path else None
            if kind == "CASE" and not new_path.lower().endswith(".pdf"):
                raise ApiError("FILE_INVALID", "案件仅支持PDF")
            row.title, row.kind, row.source_date, row.private_path = title.strip(), kind, source_date, new_path
            row.revision += 1
            row.active, row.state, row.error_code = False, "QUEUED", None
            row.save()
            CyberJob.objects.create(kind="INGEST", object_id=str(row.pk), revision=row.revision)
            if old_path != new_path:
                from pathlib import Path
                transaction.on_commit(lambda: Path(old_path).unlink(missing_ok=True))
        self.pending_upload = None
        return Response(document_out(row), status=202)

    def delete(self, request, document_id):
        from .models import CyberDocument
        from pathlib import Path
        with transaction.atomic():
            row = CyberDocument.objects.select_for_update().filter(pk=document_id).first()
            if not row:
                raise NotFound()
            row.active, row.state = False, "DELETE_PENDING"
            row.revision += 1
            row.save()
            row.chunks.all().delete()
        try:
            if row.private_path:
                Path(row.private_path).unlink(missing_ok=True)
            row.state, row.private_path = "DELETED", ""
            row.save(update_fields=["state", "private_path", "updated_at"])
        except OSError:
            raise ApiError("DELETE_PENDING", "资料已撤销，文件删除待重试", 503) from None
        return Response({"state": "DELETED"})


class Capabilities(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        return Response({"eligible": eligible(request.user), "notice_version": NOTICE_VERSION, "notice": NOTICE,
                         "limits": {"question_chars": 2000, "audio_bytes": 10 * 1024 * 1024, "audio_seconds": 60, "audio_formats": ["wav", "mp3"]}})


class Transcriptions(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        require_eligible(request.user)
        if request.data.get("notice_version") != NOTICE_VERSION:
            raise ApiError("NOTICE_REQUIRED", "请确认当前告知")
        audio = request.FILES.get("audio")
        from .conf import MAX_FILE_BYTES
        if audio is None or audio.size > MAX_FILE_BYTES:
            raise ApiError("AUDIO_LIMIT", "语音须不超过10MiB", 413)
        data = audio.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise ApiError("AUDIO_LIMIT", "语音过大", 413)
        from .audio import validate_audio
        from .providers import transcribe, ProviderError
        try:
            mime, filename = validate_audio(data)
        except ValueError:
            raise ApiError("AUDIO_INVALID", "无法验证语音格式或时长，请使用60秒内WAV或MP3") from None
        try:
            text = transcribe(data, mime, filename)
        except ProviderError:
            raise ApiError("ASR_FAILED", "语音识别不可用，请使用文字输入", 503) from None
        require_eligible(request.user)
        return Response({"text": text})


class Questions(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        from uuid import UUID
        require_eligible(request.user)
        data = request.data
        if not isinstance(data, dict) or not isinstance(data.get("question"), str) or not 1 <= len(data["question"].strip()) <= 2000:
            raise ApiError("INVALID_QUESTION", "问题须为1–2000字")
        if data.get("notice_version") != NOTICE_VERSION:
            raise ApiError("NOTICE_REQUIRED", "请阅读并确认当前版本告知")
        try:
            request_id = UUID(str(data.get("client_request_id")))
        except (ValueError, TypeError):
            raise ApiError("INVALID_REQUEST_ID", "请求编号不合法") from None
        with transaction.atomic():
            from .jobs import capacity_lock
            capacity_lock()
            previous = CyberQuestion.all_objects.filter(user=request.user, client_request_id=request_id).first()
            if previous:
                if previous.expires_at <= timezone.now():
                    raise ApiError("REQUEST_EXPIRED", "请求编号已到期，请创建新请求", 409)
                return Response({"id": str(previous.pk), "state": previous.state}, status=201)
            if CyberJob.objects.filter(state__in=["QUEUED", "RUNNING"]).count() + 2 > MAX_QUEUED:
                raise ApiError("CYBER_CAPACITY", "任务队列已满，请稍后重试", 429)
            row = CyberQuestion.objects.create(user=request.user, question=data["question"].strip(),
                                               notice_version=NOTICE_VERSION, client_request_id=request_id)
            CyberJob.objects.create(kind="QUESTION", object_id=str(row.pk))
            CyberJob.objects.create(kind="RISK", object_id=str(row.pk))
        return Response({"id": str(row.pk), "state": "QUEUED"}, status=201)


def owned(user, question_id):
    require_eligible(user)
    row = CyberQuestion.objects.filter(pk=question_id, user=user).first()
    if not row:
        raise NotFound()
    return row


class Cancel(APIView):
    permission_classes = [IsMember]

    def post(self, request, question_id):
        row = owned(request.user, question_id)
        changed = CyberQuestion.objects.filter(pk=row.pk, state__in=["QUEUED", "RUNNING"]).update(state="CANCELLED")
        if changed:
            CyberJob.objects.filter(kind="QUESTION", object_id=str(row.pk), state__in=["QUEUED", "RUNNING"]).update(state="CANCELLED")
        row.refresh_from_db()
        return Response({"state": row.state})


class Stream(APIView):
    permission_classes = [IsMember]

    def get(self, request, question_id):
        row = owned(request.user, question_id)
        try:
            after = int(request.query_params.get("after", 0))
            if after < 0:
                raise ValueError()
        except (TypeError, ValueError):
            raise ApiError("INVALID_CURSOR", "游标须为非负整数") from None

        def chunks():
            seq, finished = after, False
            progress_state = None
            deadline, heartbeat = time.monotonic() + 90, time.monotonic() + 15
            try:
                while time.monotonic() < deadline:
                    require_eligible(request.user)
                    current = CyberQuestion.objects.filter(pk=row.pk, user=request.user).first()
                    if current is None or current.state in ("FAILED", "CANCELLED", "DISCONNECTED"):
                        yield 'data: ' + json.dumps({"seq": seq + 1, "type": "error", "data": {"code": "ANSWER_INCOMPLETE", "message": "回答未完成"}}) + '\n\n'
                        return
                    # Public task state only; never expose model reasoning or unprotected material.
                    # SSE comments keep progress separate from audited answer event cursors.
                    if current.state in ("QUEUED", "RUNNING") and current.state != progress_state:
                        progress_state = current.state
                        yield ': progress ' + progress_state + '\n\n'
                    events = list(CyberEvent.objects.filter(question_id=row.pk, seq__gt=seq).order_by("seq")[:10])
                    for event in events:
                        require_eligible(request.user)
                        from .models import CyberDocument
                        source_event = CyberEvent.objects.filter(question_id=row.pk, type="sources").first()
                        versions = {int(source["source_id"].split(":")[0]): int(source["source_id"].split(":")[1]) for source in (source_event.payload.get("sources", []) if source_event else [])}
                        # Audit delivery intent commits before handoff; source locks below only serialize revocation.
                        event.emitted_at = timezone.now()
                        event.save(update_fields=["emitted_at"])
                        with transaction.atomic():
                            documents = list(CyberDocument.objects.select_for_update().filter(pk__in=versions).order_by("pk"))
                            if len(documents) != len(versions) or any(not doc.active or doc.state != "READY" or doc.revision != versions[doc.pk] for doc in documents):
                                raise ApiError("SOURCE_REVOKED", "资料已变更，请重新提问", 409)
                            seq = event.seq
                            if event.type == "done":
                                finished = True
                            yield "data: " + json.dumps({"seq": seq, "type": event.type, "data": event.payload}, ensure_ascii=False) + "\n\n"
                        if event.type == "done":
                            finished = True
                            return
                    if time.monotonic() >= heartbeat:
                        yield ": heartbeat\n\n"
                        heartbeat = time.monotonic() + 15
                    close_old_connections()
                    time.sleep(0.25)
                yield "data: " + json.dumps({"seq": seq + 1, "type": "error", "data": {"code": "ANSWER_TIMEOUT", "message": "回答超时，未完成"}}) + "\n\n"
            except ApiError as error:
                CyberEvent.objects.filter(question_id=row.pk, seq__gt=seq, emitted_at__isnull=False).update(emitted_at=None)
                yield "data: " + json.dumps({"seq": seq + 1, "type": "error", "data": {"code": error.code, "message": error.message}}) + "\n\n"
            except Exception:
                yield "data: " + json.dumps({"seq": seq + 1, "type": "error", "data": {"code": "STREAM_FAILED", "message": "回答传输失败，未完成"}}) + "\n\n"
            finally:
                if not finished:
                    CyberQuestion.objects.filter(pk=row.pk, state__in=["QUEUED", "RUNNING", "COMPLETE"]).update(state="DISCONNECTED")
                    CyberJob.objects.filter(kind="QUESTION", object_id=str(row.pk), state__in=["QUEUED", "RUNNING"]).update(state="CANCELLED")
        response = StreamingHttpResponse(chunks(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


class Audits(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, question_id=None):
        rows = CyberQuestion.objects.order_by("-created_at")
        if question_id:
            rows = rows.filter(pk=question_id)
            if not rows.exists():
                raise NotFound()
        if request.query_params.get("user_id"):
            try:
                user_id = int(request.query_params["user_id"])
                if user_id < 1:
                    raise ValueError()
            except ValueError:
                raise ApiError("INVALID_USER_ID", "用户编号不合法") from None
            rows = rows.filter(user_id=user_id)
        if request.query_params.get("state"):
            state = request.query_params["state"]
            if state not in ("QUEUED", "RUNNING", "COMPLETE", "FAILED", "CANCELLED", "DISCONNECTED"):
                raise ApiError("INVALID_STATE", "状态不合法")
            rows = rows.filter(state=state)
        page, size = page_args(request)
        results = []
        for row in rows[(page - 1) * size:page * size]:
            risk = CyberRisk.objects.filter(question=row).values("state", "type", "evidence", "reason", "review_result", "review_note").first()
            results.append({"id": str(row.pk), "user_id": row.user_id, "question": row.question, "state": row.state,
                            "delivery_state": "INTERRUPTED" if row.state in ("DISCONNECTED", "CANCELLED") else "ATTEMPTED_COMPLETE" if row.events.filter(type="done", emitted_at__isnull=False).exists() else "UNCONFIRMED",
                            "delivery_notice": "仅记录服务端准备/尝试发送的片段；网络实际接收及用户阅读均未确认。",
                            "sent_events": list(row.events.filter(emitted_at__isnull=False).values("seq", "type", "payload", "emitted_at")),
                            "risk": risk or {"state": "FAILED"}, "expires_at": row.expires_at})
        return Response({"count": rows.count(), "results": results, "page": page, "page_size": size})


class Review(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, question_id):
        if not CyberQuestion.objects.filter(pk=question_id).exists():
            raise NotFound()
        result, note = request.data.get("result"), request.data.get("note", "")
        if result not in ("CONFIRMED", "FALSE_POSITIVE", "UNCERTAIN") or not isinstance(note, str) or len(note) > 1000:
            raise ApiError("INVALID_REVIEW", "复核内容不合法")
        changed = CyberRisk.objects.filter(question_id=question_id).update(review_result=result, review_note=note,
                                                                          reviewer=request.user, reviewed_at=timezone.now())
        if not changed:
            raise NotFound()
        return Response({"result": result, "note": note})


class ProviderConfig(APIView):
    """MOD-408 / IFC-418,419: view/edit provider configuration (masked read, blank api_key keeps)."""
    permission_classes = [IsAdmin]

    def get(self, request):
        from .conf import get_provider_config
        from .serializers import serialize_config
        return Response(serialize_config(get_provider_config()))

    def put(self, request):
        from .conf import get_provider_config, invalidate_provider_config_cache
        from .models import CyberProviderSetting
        from .serializers import parse_config_input, serialize_config
        from .audit import record_config_audit
        changes = parse_config_input(request.data)
        changed_fields = []
        with transaction.atomic():
            row, _ = CyberProviderSetting.objects.get_or_create(pk=1)
            if "hosts" in changes and changes["hosts"] != row.hosts:
                row.hosts = changes["hosts"]
                changed_fields.append("hosts")
            for kind in ("llm", "embed", "asr", "ocr"):
                if kind not in changes:
                    continue
                block = changes[kind]
                for field in ("base_url", "model"):
                    if field in block and block[field] != getattr(row, kind + "_" + field):
                        setattr(row, kind + "_" + field, block[field])
                        changed_fields.append(kind + "." + field)
                if block.get("api_key", "") != "" and block["api_key"] != getattr(row, kind + "_api_key"):
                    setattr(row, kind + "_api_key", block["api_key"])
                    changed_fields.append(kind + ".api_key")
            if "capacity" in changes:
                for field, value in changes["capacity"].items():
                    if value != getattr(row, field):
                        setattr(row, field, value)
                        changed_fields.append("capacity." + field)
            if changed_fields:
                row.updated_by = request.user
                row.save()
        invalidate_provider_config_cache()
        detail = "changed=" + (",".join(changed_fields) if changed_fields else "no_change")
        detail = detail.replace(".api_key", ".api_key[REDACTED]")
        record_config_audit(request.user, "SAVE_CONFIG", result="SUCCESS", detail=detail)
        return Response(serialize_config(get_provider_config()))


class Restart(APIView):
    """MOD-409 / IFC-420: trigger a whitelisted service restart with a 30s cooldown."""
    permission_classes = [IsAdmin]

    def post(self, request):
        from .audit import record_config_audit
        from .services import restart_service, last_restart_accepted_at, RESTART_COOLDOWN_SECONDS, VALID_TARGETS
        target = request.data.get("target")
        if target not in VALID_TARGETS:
            raise ApiError("INVALID_TARGET", "重启目标须为 worker 或 all")
        last = last_restart_accepted_at()
        if last is not None:
            elapsed = (timezone.now() - last).total_seconds()
            if elapsed < RESTART_COOLDOWN_SECONDS:
                retry_after = int(RESTART_COOLDOWN_SECONDS - elapsed) + 1
                raise ApiError("RESTART_COOLDOWN", "操作过于频繁，请稍后再试", 429, {"retry_after": retry_after})
        record_config_audit(request.user, "RESTART", target=target, result="ACCEPTED",
                            detail="restart accepted target=" + target)
        try:
            restart_service(target)
        except ApiError:
            record_config_audit(request.user, "RESTART", target=target, result="FAILED",
                                detail="restart execution failed target=" + target)
            raise
        return Response({"accepted": True, "target": target}, status=202)


class ProviderCheck(APIView):
    """Explicit admin action only: two minimal paid probes, never on GET/save."""
    permission_classes = [IsAdmin]

    def post(self, request):
        from .conf import get_provider_config, is_configured
        from .local_client import local_status
        from . import providers
        from .models import CyberConfigAudit
        from .audit import record_config_audit
        if CyberConfigAudit.objects.filter(action="CHECK_CONFIG", created_at__gte=timezone.now() - timedelta(seconds=60)).exists():
            raise ApiError("CHECK_COOLDOWN", "请在60秒后再次检测", 429)
        record_config_audit(request.user, "CHECK_CONFIG", result="STARTED", detail="explicit minimal model probes")
        config = get_provider_config()
        result = {}
        for kind in ("llm", "embed"):
            if not is_configured(config):
                result[kind] = {"ready": False, "state": "KEY_CONFLICT" if config.get("key_conflict") else "KEY_OR_PRESET_MISSING"}
                continue
            try:
                if kind == "llm":
                    providers.chat([{"role": "user", "content": "仅回复OK"}])
                else:
                    providers.embed(["连接测试"])
                result[kind] = {"ready": True, "state": "VERIFIED"}
            except providers.ProviderError:
                result[kind] = {"ready": False, "state": "PROVIDER_CHECK_FAILED"}
        result.update(local_status())
        return Response({"capabilities": result})


class ServicesStatus(APIView):
    """MOD-409 / IFC-421: report worker + backend active state from systemctl."""
    permission_classes = [IsAdmin]

    def get(self, request):
        from .services import service_status
        from .local_client import local_status
        return Response({**service_status(), "local": local_status()})
