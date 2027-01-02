"""MOD-401: qualified question APIs; only persisted protected events stream."""
import json
import time
from contextlib import nullcontext
from datetime import timedelta

from django.db import transaction
from django.db.models.functions import Coalesce
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, NotFound
from apps.core.permissions import IsMember, IsAdmin
from .conf import NOTICE, NOTICE_VERSION, MAX_QUEUED
from .models import CyberEvent, CyberJob, CyberQuestion, CyberRisk, CyberSession
from .permissions import require_eligible, member_eligible
from .feature_config import cyber_enabled, set_cyber_enabled
from . import kb_folders, kb_admin


def page_args(request):
    try:
        page, size = int(request.query_params.get("page", 1)), int(request.query_params.get("page_size", 20))
        if page < 1 or not 1 <= size <= 100:
            raise ValueError()
        return page, size
    except (TypeError, ValueError):
        raise ApiError("INVALID_PAGE", "分页参数不合法") from None


def document_out(row):
    from pathlib import Path
    data = {key: getattr(row, key) for key in ("id", "revision", "title", "kind", "state", "error_code", "source_date")}
    data.update({
        "locations": row.locations(), "slicing": row.slicing,
        "valid_from": row.valid_from, "valid_until": row.valid_until, "validity": row.validity,
        "version": row.version, "active": row.active, "edition": row.edition, "note": row.note,
        "format": Path(row.private_path).suffix[1:].upper(), "updated_at": row.updated_at,
        "chunk_count": getattr(row, 'chunk_count', None), "trashed_at": row.trashed_at,
        "trash_state": row.trash_state,
        "folder_id": row.folder_id,
        "folder_name": row.folder.name if row.folder_id and row.folder else None,
    })
    return data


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
    if suffix == ".txt" and kind in ("GENERAL", "LAW"):
        from .parsers import ParseError, plain_text
        try:
            plain_text(upload.read(MAX_FILE_BYTES + 1))
        except ParseError as exc:
            raise ApiError("FILE_INVALID", "请选择非空 UTF-8 文本，最多 350 万字") from exc
        upload.seek(0)
        valid = True
    if not valid or (kind == "CASE" and suffix not in (".pdf", ".docx")):
        raise ApiError("FILE_INVALID", "文件格式不合法；案件仅支持PDF、Word")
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
        rows = CyberDocument.objects.select_related("folder").order_by("-pk")
        if document_id:
            row = kb_admin.with_chunk_count(rows.filter(pk=document_id)).first()
            if row is None:
                raise NotFound()
            return Response(document_out(row))
        return kb_admin.list_docs(request, rows)

    def post(self, request):
        from .models import CyberDocument
        title, kind = request.data.get("title"), request.data.get("kind")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or kind not in ("GENERAL", "CASE", "LAW"):
            raise ApiError("DOCUMENT_INVALID", "标题或分类不合法")
        folder_id = kb_folders.resolve_folder_ref(request.data.get("folder_id"))
        # 资料日期不再由上传者手填，统一记录上传当天（北京时间）
        source_date = timezone.localdate()
        private_path = save_upload(request.FILES.get("file"), kind)
        try:
            with transaction.atomic():
                from .jobs import capacity_lock
                capacity_lock()
                folder = kb_folders.require_folder(folder_id) if folder_id is not None else None
                kb_folders.check_scope(folder, kind)
                if CyberJob.objects.filter(state="QUEUED").count() >= MAX_QUEUED:
                    raise ApiError("CYBER_CAPACITY", "任务队列已满", 429)
                row = CyberDocument.objects.create(title=title.strip(), kind=kind, source_date=source_date,
                                                   private_path=private_path, folder=folder, **kb_admin.metadata(request.data))
                CyberJob.objects.create(kind="INGEST", object_id=str(row.pk), revision=row.revision)
                kb_folders.record_kb_audit(request.user, "CYBER_DOCUMENT_UPLOADED", "cyber_document", row.pk,
                                           {"title": row.title, "kind": kind, "folder_id": folder_id})
        except Exception:
            from pathlib import Path
            Path(private_path).unlink(missing_ok=True)
            raise
        return Response(document_out(row), status=202)

    def patch(self, request, document_id):
        from .models import CyberDocument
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
            if (revision != row.revision or row.state in kb_admin.HIDDEN or
                    ('expected_version' in request.data and
                     kb_folders.parse_expected_version(request.data['expected_version']) != row.version)):
                raise ApiError("REVISION_CONFLICT", "版本已变化", 409)
            title, kind = request.data.get("title", row.title), request.data.get("kind", row.kind)
            if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or kind not in ("GENERAL", "CASE", "LAW"):
                raise ApiError("DOCUMENT_INVALID", "标题或分类不合法")
            if "folder_id" in request.data:
                target_folder_id = kb_folders.resolve_folder_ref(request.data.get("folder_id"))
                row.folder = kb_folders.require_folder(target_folder_id) if target_folder_id is not None else None
            if kind != row.kind and row.links.exists():
                raise ApiError('SHARED_DOCUMENT', '请通过多库关联调整共享资料所属库', 409)
            kb_folders.check_scope(row.folder, kind)
            previous_edition = row.edition
            for name, value in kb_admin.metadata(request.data, row).items():
                setattr(row, name, value)
            if "expected_version" in request.data and "file" not in request.FILES:
                kb_admin.check_format(row, kind)
                row.title, row.kind = title.strip(), kind
                row.version += 1
                row.save()
                kb_folders.record_kb_audit(request.user, "CYBER_DOCUMENT_UPDATED", "cyber_document", row.pk,
                                           {"title": row.title, "kind": kind, "folder_id": row.folder_id})
                return Response(document_out(row))
            source_date = row.source_date
            old_path = row.private_path
            if CyberJob.objects.filter(state="QUEUED").count() >= MAX_QUEUED:
                raise ApiError("CYBER_CAPACITY", "任务队列已满", 429)
            new_path = save_upload(request.FILES["file"], kind) if "file" in request.FILES else old_path
            if "file" in request.FILES:
                # 替换文件视为重新上传，资料日期更新为上传当天
                source_date = timezone.localdate()
            self.pending_upload = new_path if new_path != old_path else None
            if kind == "CASE" and not new_path.lower().endswith((".pdf", ".docx")):
                raise ApiError("FILE_INVALID", "案件仅支持PDF、Word")
            if old_path and old_path != new_path:
                kb_admin.archive(row, previous_edition)
            if old_path != new_path:
                self.pending_upload = new_path
                for linked in row.links.all():
                    if linked.kind == 'CASE' and not new_path.lower().endswith(('.pdf', '.docx')):
                        raise ApiError('FILE_INVALID', '已关联案件库，仅支持 PDF 和 DOCX')
                row.slicing = {}
                row.reviewed_digest = ''
            row.title, row.kind, row.source_date, row.private_path = title.strip(), kind, source_date, new_path
            row.revision += 1
            row.version += 1
            row.active, row.state, row.error_code = False, "QUEUED", None
            row.save()
            CyberJob.objects.create(kind="INGEST", object_id=str(row.pk), revision=row.revision)
            kb_folders.record_kb_audit(request.user, "CYBER_DOCUMENT_UPDATED", "cyber_document", row.pk,
                                       {"title": row.title, "kind": kind, "folder_id": row.folder_id,
                                        "file_replaced": "file" in request.FILES})

        self.pending_upload = None
        return Response(document_out(row), status=202)

    def delete(self, request, document_id):
        from .models import CyberDocument
        from pathlib import Path
        expected_raw = request.query_params.get("expected_version")
        expected_version = kb_folders.parse_expected_version(expected_raw) if expected_raw is not None else None
        with transaction.atomic():
            row = CyberDocument.objects.select_for_update().filter(pk=document_id).first()
            if not row:
                raise NotFound()
            if expected_version is not None and (row.version != expected_version or row.state == "DELETED"):
                raise ApiError("REVISION_CONFLICT", kb_folders.VERSION_CONFLICT_MESSAGE, 409)
            if row.state in kb_admin.HIDDEN:
                raise ApiError("REVISION_CONFLICT", kb_folders.VERSION_CONFLICT_MESSAGE, 409)
            row.active, row.state = False, "DELETE_PENDING"
            row.revision += 1
            row.version += 1
            row.folder = None
            row.save()
            row.chunks.all().delete()
            kb_folders.record_kb_audit(request.user, "CYBER_DOCUMENT_DELETED", "cyber_document", row.pk,
                                       {"title": row.title})
        try:
            kb_admin.delete_history(row.pk)
            if row.private_path:
                Path(row.private_path).unlink(missing_ok=True)
            row.state, row.private_path = "DELETED", ""
            row.save(update_fields=["state", "private_path", "updated_at"])
        except OSError:
            raise ApiError("DELETE_PENDING", "资料已撤销，文件删除待重试", 503) from None
        return Response({"state": "DELETED"})


class Folders(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(kb_folders.folder_tree())

    def post(self, request):
        if not isinstance(request.data, dict):
            raise ApiError("FOLDER_INVALID", "请求体须为对象")
        folder = kb_folders.create_folder(request.data.get("name"), request.data.get("parent_id"),
                                          admin=request.user, scope=request.data.get("scope", ""))
        return Response(kb_folders.folder_payload(folder), status=201)


class FolderDetail(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, folder_id):
        data = request.data
        if not isinstance(data, dict):
            raise ApiError("FOLDER_INVALID", "请求体须为对象")
        changes = {}
        if "name" in data:
            changes["name"] = data.get("name")
        if "parent_id" in data:
            changes["parent_id"] = data.get("parent_id")
        folder = kb_folders.update_folder(folder_id, expected_version=data.get("expected_version"),
                                          admin=request.user, **changes)
        return Response(kb_folders.folder_payload(folder))

    def delete(self, request, folder_id):
        kb_folders.delete_folder(folder_id, expected_version=request.query_params.get("expected_version"),
                                 admin=request.user)
        return Response({"id": folder_id, "state": "DELETED"})


class DocumentRename(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, document_id):
        data = request.data if isinstance(request.data, dict) else {}
        row = kb_folders.rename_document(document_id, data.get("title"), data.get("expected_version"),
                                         admin=request.user)
        return Response(document_out(row))


class DocumentMove(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, document_id):
        data = request.data
        if not isinstance(data, dict):
            raise ApiError("FOLDER_INVALID", "请求体须为对象")
        if "folder_id" not in data:
            raise ApiError("FOLDER_INVALID", "请提供合法的目标文件夹")
        row = kb_folders.move_document(document_id, data.get("folder_id"), data.get("expected_version"),
                                       admin=request.user)
        return Response(document_out(row))


class Capabilities(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        enabled = cyber_enabled()
        allowed = enabled and member_eligible(request.user)
        gate = None
        if not enabled:
            gate = 'DISABLED'
        elif not allowed:
            if not request.user.phone:
                gate = 'PHONE'
            elif request.user.appeals.filter(status='PENDING').exists():
                gate = 'OWNER_PENDING'
            elif request.user.resident_applications.filter(status='PENDING').exists():
                gate = 'RESIDENT_PENDING'
            else:
                gate = 'CERTIFY'
        return Response({'user_id': request.user.pk, 'gate': gate, 'enabled': enabled, "eligible": allowed, "notice_version": NOTICE_VERSION, "notice": NOTICE,
                         "limits": {"inquiry_chars": 2000, "audio_bytes": 10 * 1024 * 1024, "audio_seconds": 60, "audio_formats": ["wav", "mp3"]}})


class Transcriptions(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        require_eligible(request.user)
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


class Meditations(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        require_eligible(request.user)
        if request.data != {}:
            raise ApiError('INVALID_MEDITATION', '请求体须为空对象')
        row = CyberSession.objects.create(user=request.user)
        return Response({'id': str(row.pk)}, status=201)

    def _owned(self, request, meditation_id):
        require_eligible(request.user)
        meditation = CyberSession.objects.filter(pk=meditation_id, user=request.user, hidden=False).first()
        if not meditation:
            raise NotFound()
        return meditation

    def put(self, request, meditation_id=None):
        meditation = self._owned(request, meditation_id)
        data = request.data
        title = data.get('title') if isinstance(data, dict) else None
        if not isinstance(title, str) or set(data) != {'title'} or not 1 <= len(title.strip()) <= 50:
            raise ApiError('INVALID_TITLE', '冥想名称须为 1–50 字')
        meditation.title = title.strip()
        meditation.save(update_fields=['title'])
        return Response({'id': str(meditation.pk), 'title': meditation.title})

    def delete(self, request, meditation_id=None):
        meditation = self._owned(request, meditation_id)
        # Remove from the member's history without cascading into audit and risk records.
        CyberSession.objects.filter(pk=meditation.pk).update(hidden=True, title='')
        return Response(status=204)

    def get(self, request, meditation_id=None):
        if meditation_id is None:
            from django.db.models import OuterRef, Subquery, Q
            from django.db.models.functions import Substr
            require_eligible(request.user)
            page, size = page_args(request)
            rounds = CyberQuestion.objects.filter(user=request.user, session_id=OuterRef('pk'))
            rows = CyberSession.objects.filter(user=request.user, hidden=False).annotate(
                latest=Subquery(rounds.order_by('-created_at').values('created_at')[:1]),
                first_inquiry=Substr(Subquery(rounds.order_by('created_at', 'id').values('question')[:1]), 1, 40),
            ).filter(latest__isnull=False).order_by('-latest', '-id')
            search = request.query_params.get('q', '').strip()[:50]
            if search:
                rows = rows.filter(Q(title__icontains=search) | Q(title='', first_inquiry__icontains=search))
            items = list(rows[(page - 1) * size:page * size + 1])
            return Response({'items': [{'id': str(row.pk), 'title': row.title or row.first_inquiry,
                                        'updated_at': row.latest.isoformat()} for row in items[:size]],
                             'has_more': len(items) > size})
        meditation = self._owned(request, meditation_id)
        try:
            if set(request.query_params) - {'limit', 'before'}:
                raise ValueError()
            limit = int(request.query_params.get('limit', 20))
            if not 1 <= limit <= 50:
                raise ValueError()
            rows = CyberQuestion.objects.filter(user=request.user, session=meditation).order_by('-created_at', '-id')
            if request.query_params.get('before'):
                from uuid import UUID
                from django.db.models import Q
                before = rows.filter(pk=UUID(request.query_params['before'])).first()
                if not before:
                    raise ValueError()
                rows = rows.filter(Q(created_at__lt=before.created_at) | Q(created_at=before.created_at, id__lt=before.pk))
        except (ValueError, TypeError):
            raise ApiError('INVALID_CURSOR', '分页参数不合法') from None
        turns = list(rows[:limit + 1])
        messages = []
        for row in turns[:limit]:
            events = list(row.events.order_by('seq'))
            from .sessions import approved_text, valid_turn
            available = valid_turn(request.user, row)
            published = available and row.state == 'COMPLETE'
            messages.append({'id': str(row.pk), 'inquiry': row.question, 'state': row.state, 'outcome': row.outcome,
                             'text': approved_text(events) if published else '',
                             'sources': next((e.payload.get('sources', []) for e in events if e.type == 'sources'), []) if published else [],
                             'unavailable': not available,
                             'diagnostic_id':str(row.pk), 'process':__import__('apps.cyber.observability',fromlist=['public_process']).public_process(row),
                             'last_seq': events[-1].seq if events else 0})
        return Response({'id': str(meditation.pk), 'rounds': messages, 'next_before': str(turns[limit - 1].pk) if len(turns) > limit else None})


_RECEIVED = '已收到探寻，正在分析并检索相关材料…'


class Inquiries(APIView):
    permission_classes = [IsMember]

    def post(self, request):
        from uuid import UUID
        begin = time.perf_counter()
        require_eligible(request.user)
        data = request.data
        if not isinstance(data, dict) or not isinstance(data.get("inquiry"), str) or not 1 <= len(data["inquiry"].strip()) <= 2000:
            raise ApiError("INVALID_INQUIRY", "探寻内容须为1–2000字")
        try:
            request_id = UUID(str(data.get("client_request_id")))
        except (ValueError, TypeError):
            raise ApiError("INVALID_REQUEST_ID", "请求编号不合法") from None
        with transaction.atomic():
            from .jobs import capacity_lock
            lock_start = time.perf_counter()
            capacity_lock()
            lock_ms = (time.perf_counter() - lock_start) * 1000
            previous = CyberQuestion.all_objects.filter(user=request.user, client_request_id=request_id).first()
            if previous:
                if previous.expires_at <= timezone.now():
                    raise ApiError("REQUEST_EXPIRED", "请求编号已到期，请创建新请求", 409)
                if previous.question != data['inquiry'].strip() or (data.get('meditation_id') and str(previous.session_id) != str(data['meditation_id'])):
                    raise ApiError('REQUEST_CONFLICT', '请求编号已用于不同探寻或冥想', 409)
                return Response({"id": str(previous.pk), 'diagnostic_id':str(previous.pk), 'meditation_id': str(previous.session_id), "state": previous.state}, status=201)
            if CyberJob.objects.filter(kind='QUESTION', state__in=["QUEUED", "RUNNING"]).count() + 1 > MAX_QUEUED:
                raise ApiError("CYBER_CAPACITY", "任务队列已满，请稍后重试", 429)
            if data.get('meditation_id'):
                try:
                    session = CyberSession.objects.filter(pk=UUID(str(data['meditation_id'])), user=request.user, hidden=False).first()
                except (ValueError, TypeError):
                    raise ApiError('INVALID_MEDITATION', '冥想编号不合法') from None
                if not session:
                    raise NotFound()
            else:
                session = CyberSession.objects.create(user=request.user)
            from .conf import orchestration_config
            config = orchestration_config()
            row = CyberQuestion.objects.create(user=request.user, question=data["inquiry"].strip(), session=session,
                                               notice_version=NOTICE_VERSION, client_request_id=request_id,
                                               deadline_at=timezone.now() + timedelta(seconds=config['deadline']), budget=config)
            CyberJob.objects.create(kind="QUESTION", object_id=str(row.pk))
            from .live_stream import notify_question_ready
            # 提交即回执：前端不必等待 worker 领取或模型首 token 才有反馈。
            CyberEvent.objects.create(question=row, seq=1, type='thinking',
                payload={'version': 1, 'task_id': None, 'expert': 'coordinator',
                         'text': _RECEIVED})
            before_commit = timezone.now().timestamp()
            transaction.on_commit(lambda: notify_question_ready(row.pk, before_commit))
        response = Response({"id": str(row.pk), 'diagnostic_id':str(row.pk), 'meditation_id': str(row.session_id), "state": "QUEUED"}, status=201)
        response['Server-Timing'] = (f'capacity;dur={lock_ms:.1f}, '
                                     f'admission;dur={(time.perf_counter() - begin) * 1000:.1f}')
        return response


def owned(user, inquiry_id):
    require_eligible(user)
    row = CyberQuestion.objects.filter(pk=inquiry_id, user=user, cyberlabrun__isnull=True).first()
    if not row:
        raise NotFound()
    return row


class Disconnect(APIView):
    permission_classes = [IsMember]

    def post(self, request, inquiry_id):
        row = owned(request.user, inquiry_id)
        if request.data != {}:
            raise ApiError('INVALID_DISCONNECT', '请求体须为空对象')
        with transaction.atomic():
            row = CyberQuestion.objects.select_for_update().get(pk=row.pk)
            if row.state in ('QUEUED', 'RUNNING'):
                from .orchestrator import terminal
                terminal(row.pk, 'CANCELLED')
                CyberJob.objects.filter(kind="QUESTION", object_id=str(row.pk), state__in=["QUEUED", "RUNNING"]).update(state="CANCELLED", error_code="CANCELLED", lease_until=None)
        row.refresh_from_db()
        return Response({"state": row.state})


class ResponseStream(APIView):
    permission_classes = [IsMember]

    def get(self, request, inquiry_id):
        row = owned(request.user, inquiry_id)
        try:
            after = int(request.query_params.get("after", 0))
            if not 0 <= after <= 2147483647 or set(request.query_params) - {'after'}:
                raise ValueError()
        except (TypeError, ValueError):
            raise ApiError("INVALID_CURSOR", "游标须为非负整数") from None

        def chunks():
            from .delivery import DeliveryIntents, PROGRESS, PROTECTED, use_journal
            from . import live_stream
            intents = DeliveryIntents(row.pk) if use_journal() else None
            streaming = intents is not None and live_stream.enabled()
            seq = after
            revision_seq = None
            heartbeat = time.monotonic() + 15
            idle_delay = .05
            try:
                while True:
                    require_eligible(request.user)
                    current = CyberQuestion.objects.only('state').filter(pk=row.pk, user=request.user).first()
                    if current is None:
                        raise ApiError('RESPONSE_EXPIRED', '回应已到期', 410)
                    events = list(current.events.filter(seq__gt=seq).order_by('seq')[:30])
                    if not events and current.state in ('COMPLETE', 'FAILED', 'CANCELLED', 'DISCONNECTED'):
                        return
                    if not events and streaming:
                        frame = live_stream.read(row.pk, seq)
                        if frame is not None:
                            events = [frame]
                    # Process facts already waiting together share one durable
                    # delivery intent. Content frames retain individual revocation
                    # boundaries, including sources -> delta -> done.
                    batches = []
                    for event in events:
                        if event.type == 'process' and batches and batches[-1][0].type == event.type:
                            batches[-1].append(event)
                        else:
                            batches.append([event])
                    for batch in batches:
                        event = batch[0]
                        require_eligible(request.user)
                        # Older workers persisted previews before review. Preserve
                        # sequence numbers without issuing text delivery receipts.
                        if event.type in PROTECTED and current.state in ('QUEUED', 'RUNNING'):
                            # The publisher may have committed between the two poll queries.
                            current.refresh_from_db(fields=['state'])
                        if event.type in PROTECTED and current.state == 'COMPLETE' and revision_seq is None:
                            revision_seq = current.events.filter(type='revision').order_by('-seq').values_list('seq', flat=True).first() or 0
                        legacy_reasoning = event.type == 'thinking' and (event.seq != 1 or event.payload.get('text') != _RECEIVED)
                        if (event.type == 'draft' or legacy_reasoning or event.type in PROTECTED and current.state != 'COMPLETE'
                                or event.type in ('delta', 'revision') and event.seq < (revision_seq or 0)):
                            if event.pk is None:
                                with transaction.atomic():
                                    live_stream.archive_locked(CyberQuestion.objects.select_for_update().get(pk=row.pk))
                            seq = event.seq
                            yield 'data: ' + json.dumps({'seq': seq, 'type': 'progress', 'data': {}}) + '\n\n'
                            continue
                        local = intents is not None and event.type in PROGRESS
                        checked = streaming and event.type in PROTECTED
                        with nullcontext() if local else transaction.atomic():
                            delivery = CyberQuestion.objects.filter(pk=row.pk, user=request.user)
                            if event.type in PROGRESS:
                                locked = delivery.only('state').first()
                            else:
                                locked = delivery.select_for_update().only(
                                    'state', 'context', 'session_id', 'expires_at').first()
                            if locked is None:
                                raise ApiError('RESPONSE_EXPIRED', '回应已到期', 410)
                            if event.pk is None and locked.state not in ('RUNNING', 'COMPLETE'):
                                seq = batch[-1].seq
                                continue
                            if event.type in ('sources', 'delta', 'revision'):
                                # 新回答只在审核后写入正文。兼容历史 revision 的重放。
                                if locked.state not in ('RUNNING', 'COMPLETE'):
                                    seq = batch[-1].seq
                                    continue
                                source_event = locked.events.filter(type='sources').first()
                                from .sessions import valid_turn
                                sources = source_event.payload.get('sources', []) if source_event else []
                                if not valid_turn(request.user, locked, delivery_sources=sources):
                                    raise ApiError('SOURCE_REVOKED', '资料已变更，请重新探寻', 409)
                            if event.type == 'done' and locked.state != 'COMPLETE':
                                continue
                            if intents is not None and not (local or checked):
                                # The terminal transaction also persists receipts
                                # before scheduling risk analysis.
                                intents.flush()
                            journaled = (local or checked) and intents.record(batch, checked=checked)
                            if not journaled and event.pk is None:
                                # No safe synchronous UPDATE for an unarchived frame.
                                # Do not send it without an intent.
                                raise ApiError('STREAM_FAILED', '回应传输失败，未完成', 503)
                            if not journaled and len(batch) > 1:
                                locked.events.filter(pk__in=[item.pk for item in batch], emitted_at__isnull=True).update(
                                    emitted_at=timezone.now())
                            elif not journaled and event.emitted_at is None:
                                event.emitted_at = Coalesce('emitted_at', timezone.now())
                                event.save(update_fields=['emitted_at'])
                            if event.type == 'done' and not CyberJob.objects.filter(kind='RISK', object_id=str(row.pk)).exists():
                                CyberJob.objects.create(kind='RISK', object_id=str(row.pk))
                        # Intent is durably committed before handing bytes to the network.
                        seq = batch[-1].seq
                        # Both deployed clients parse one data line per SSE frame.
                        # Keep diagnostics in a standalone comment frame.
                        prefix = ': live\n\n' if event.pk is None else ''
                        yield prefix + ''.join('data: ' + json.dumps({'seq': item.seq, 'type': item.type, 'data': item.payload}, ensure_ascii=False) + '\n\n' for item in batch)
                        if event.type in ('done', 'error'):
                            return
                    if time.monotonic() >= heartbeat:
                        yield ': heartbeat\n\n'
                        heartbeat = time.monotonic() + 15
                    # This request owns its connection until the stream ends.
                    # Do not reconnect to MySQL on every empty poll.
                    if events:
                        # Poll promptly once after progress. Slow responses
                        # still back off to the same cap, Redis uses XREAD.
                        idle_delay = .025
                        if seq == events[-1].seq:
                            continue
                    elif streaming:
                        continue  # XREAD already waited for data or a SQL notification.
                    else:
                        idle_delay = min(.12, idle_delay * 1.5)
                    time.sleep(idle_delay)
            except ApiError as error:
                yield 'data: ' + json.dumps({'seq': seq + 1, 'type': 'error', 'data': {'code': error.code, 'message': error.message, 'state': 'FAILED'}}) + '\n\n'
            except Exception:
                yield 'data: ' + json.dumps({'seq': seq + 1, 'type': 'error', 'data': {'code': 'STREAM_FAILED', 'message': '回应传输失败，未完成', 'state': 'FAILED'}}) + '\n\n'
            finally:
                if intents is not None:
                    intents.close()
        response = StreamingHttpResponse(chunks(), content_type="text/event-stream")
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        return response


def delivery_ms(question):
    """Elapsed from admission to first SSE delivery attempt, excluding progress."""
    times = {}
    events = question.events.filter(type__in=('draft', 'delta', 'done'), emitted_at__isnull=False)
    for kind, at, payload in events.order_by('emitted_at').values_list('type', 'emitted_at', 'payload'):
        if kind == 'done' or payload.get('text', '').strip():
            times.setdefault(kind, round((at - question.created_at).total_seconds() * 1000, 1))
    return times


class Audits(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, question_id=None):
        rows = CyberQuestion.objects.filter(cyberlabrun__isnull=True).order_by("-created_at")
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
            if question_id is None:
                # 列表只返回摘要；完整事件流与追踪按需经详情接口获取，避免整页数 MB 响应超时。
                risk = CyberRisk.objects.filter(question=row).values("state", "type", "review_result", "review_note").first()
                results.append({"id": str(row.pk), "user_id": row.user_id, "question": row.question, "state": row.state,
                                "delivery_state": "INTERRUPTED" if row.state in ("DISCONNECTED", "CANCELLED") else "ATTEMPTED_COMPLETE" if row.events.filter(type="done", emitted_at__isnull=False).exists() else "UNCONFIRMED",
                                "risk": risk or {"state": "FAILED"}, "expires_at": row.expires_at, "outcome": row.outcome})
                continue
            risk = CyberRisk.objects.filter(question=row).values("state", "type", "evidence", "reason", "review_result", "review_note").first()
            results.append({"id": str(row.pk), "user_id": row.user_id, "question": row.question, "state": row.state,
                            "delivery_state": "INTERRUPTED" if row.state in ("DISCONNECTED", "CANCELLED") else "ATTEMPTED_COMPLETE" if row.events.filter(type="done", emitted_at__isnull=False).exists() else "UNCONFIRMED",
                            "delivery_notice": "仅记录服务端准备/尝试发送的片段；网络实际接收及用户阅读均未确认。",
                            "delivery_ms": delivery_ms(row),
                            "sent_events": list(row.events.filter(emitted_at__isnull=False).exclude(type__in=("draft", "thinking")).values("seq", "type", "payload", "emitted_at")),
                            "risk": risk or {"state": "FAILED"}, "expires_at": row.expires_at,
                            'diagnostic_id':str(row.pk), 'process':__import__('apps.cyber.observability',fromlist=['public_process']).public_process(row),
                            'audit_persistence':__import__('apps.cyber.audit_buffer',fromlist=['persistence_for']).persistence_for(row),
                            'outcome': row.outcome, 'execution_audits': __import__('apps.cyber.performance',fromlist=['audits_for']).audits_for(row), 'orchestration': __import__('apps.cyber.execution',fromlist=['diagnostic_projection']).diagnostic_projection(row.orchestration), 'trace': list(row.traces.exclude(tool='execution_audit').values('stage', 'expert', 'tool', 'hit_count', 'elapsed_ms', 'model', 'prompt_version', 'error_code', 'metrics', 'details'))})
        return Response({"count": rows.count(), "results": results, "page": page, "page_size": size})


class Review(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, question_id):
        if not CyberQuestion.objects.filter(pk=question_id, cyberlabrun__isnull=True).exists():
            raise NotFound()
        result, note = request.data.get("result"), request.data.get("note", "")
        if result not in ("CONFIRMED", "FALSE_POSITIVE", "UNCERTAIN") or not isinstance(note, str) or len(note) > 1000:
            raise ApiError("INVALID_REVIEW", "复核内容不合法")
        changed = CyberRisk.objects.filter(question_id=question_id).update(review_result=result, review_note=note,
                                                                          reviewer=request.user, reviewed_at=timezone.now())
        if not changed:
            raise NotFound()
        return Response({"result": result, "note": note})


class FeatureConfig(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({'enabled': cyber_enabled()})

    def put(self, request):
        from .audit import record_config_audit
        data = request.data
        if not isinstance(data, dict) or set(data) != {'enabled'} or not isinstance(data['enabled'], bool):
            raise ApiError('INVALID_INPUT', 'enabled 必须为布尔值')
        with transaction.atomic():
            enabled = set_cyber_enabled(data['enabled'])
            record_config_audit(request.user, 'FEATURE_CONFIG', detail=f'enabled={str(enabled).lower()}')
        return Response({'enabled': enabled})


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
            if "chat_provider" in changes and changes["chat_provider"] != row.chat_provider:
                row.chat_provider = changes["chat_provider"]
                changed_fields.append("chat_provider")
            if changes.get("deepseek_api_key") and changes["deepseek_api_key"] != row.deepseek_api_key:
                row.deepseek_api_key = changes["deepseek_api_key"]
                changed_fields.append("deepseek.api_key")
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
