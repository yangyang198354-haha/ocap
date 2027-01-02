"""Admin-only views for the live knowledge index. Never expose file paths or vectors."""
import os
import time
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Q, Subquery, OuterRef
from django.http import FileResponse
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, NotFound
from apps.core.permissions import IsAdmin
from . import kb_folders as folders, providers, rag
from .conf import MAX_QUEUED
from .jobs import capacity_lock
from .models import CyberChunk, CyberDocument, CyberFolder, CyberJob, CyberOriginal, valid_period, CyberLibraryLink, CyberSource, library_filter

KINDS = ('GENERAL', 'CASE', 'LAW')
HIDDEN = ('TRASHED', 'DELETED', 'DELETE_PENDING')


def metadata(data, row=None):
    result = {}
    for name, maximum in (('edition', 60), ('note', 500)):
        value = data.get(name, getattr(row, name, ''))
        if not isinstance(value, str) or len(value) > maximum:
            raise ApiError('DOCUMENT_INVALID', '版本或备注格式不正确')
        result[name] = value.strip()
    from datetime import date
    for name in ('valid_from', 'valid_until'):
        raw = data.get(name)
        try:
            result[name] = (date.fromisoformat(raw) if raw not in ('', None) else None) if name in data else getattr(row, name, None)
        except (ValueError, TypeError):
            raise ApiError('INVALID_PERIOD', '请填写正确的日期') from None
    if result['valid_from'] and result['valid_until'] and result['valid_from'] > result['valid_until']:
        raise ApiError('INVALID_PERIOD', '有效期结束日期不能早于开始日期')
    return result


def file_path(row):
    base = Path(settings.BASE_DIR)
    roots = {Path(os.environ.get('CYBER_PRIVATE_ROOT', base / 'var' / 'cyber-private')).resolve()}
    # Existing Pi documents span both private stores. Never trust a directory
    # inferred from the database path, or follow a redirected legacy directory.
    for legacy in (base / 'var' / 'cyber-private', base.parent / 'cyber' / 'private'):
        if legacy.resolve() == legacy:
            roots.add(legacy)
    path = Path(row.private_path)
    if not row.private_path or path.is_symlink() or path.resolve().parent not in roots:
        raise ApiError('FILE_UNAVAILABLE', '无法访问原文件，请核对存储配置', 409)
    return path


def descendants(folder_id):
    ids = {folder_id}
    children = {}
    for key, parent in CyberFolder.objects.values_list('pk', 'parent_id'):
        children.setdefault(parent, []).append(key)
    pending = [folder_id]
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in ids:
                ids.add(child)
                pending.append(child)
    return ids


def list_docs(request, rows):
    from .views import document_out, page_args
    params = request.query_params
    page, size = page_args(request)
    if params.get('trash') == '1':
        rows = rows.filter(state__in=('TRASHED', 'DELETE_PENDING'))
    else:
        rows = rows.exclude(state__in=HIDDEN)
    kind, folder = params.get('kind'), params.get('folder_id')
    main = Q(kind=kind) if kind else Q()
    links = CyberLibraryLink.objects.all()
    if kind:
        links = links.filter(kind=kind)
    if folder == 'root':
        main &= Q(folder=None)
        links = links.filter(folder=None)
    elif folder is not None:
        key = folders.require_folder(folders.parse_folder_id(folder)).pk
        ids = descendants(key) if params.get('deep') == '1' else [key]
        main &= Q(folder_id__in=ids)
        links = links.filter(folder_id__in=ids)
    if kind or folder is not None:
        rows = rows.filter(main | Q(pk__in=links.values('document_id')))
    q = params.get('q', '').strip()
    if len(q) > 200:
        raise ApiError('INVALID_QUERY', '搜索关键字过长')
    if q:
        match = Q(title__icontains=q)
        if params.get('body') == '1':
            match |= Q(pk__in=CyberChunk.objects.filter(
                revision=F('document__revision'), text__icontains=q).values('document_id'))
            match |= Q(note__icontains=q) | Q(edition__icontains=q)
        rows = rows.filter(match)
    ext = params.get('ext', '').lower()
    if ext:
        rows = rows.filter(private_path__iendswith='.' + ext)
    state = params.get('state')
    if state == 'FUTURE':
        rows = rows.filter(valid_from__gt=timezone.localdate())
    elif state == 'EXPIRED':
        rows = rows.filter(valid_until__lt=timezone.localdate())
    elif state == 'PAUSED':
        rows = rows.filter(state='READY', active=False)
    elif state == 'READY':
        rows = rows.filter(valid_period(), state='READY', active=True)
    elif state:
        rows = rows.filter(state=state)
    rows = with_chunk_count(rows)
    order = {'updated': '-updated_at', 'title': 'title', 'chunks': '-chunk_count', 'trash': '-trashed_at'}
    rows = rows.order_by(order.get(params.get('order'), '-pk'), '-pk')
    return Response(dict(count=rows.count(), page=page, page_size=size,
                         results=[document_out(d) for d in rows[(page-1)*size:page*size]]))


def with_chunk_count(rows):
    return rows.prefetch_related('links').annotate(chunk_count=Count('chunks', filter=Q(chunks__revision=F('revision'))))


class AdminView(APIView):
    permission_classes = [IsAdmin]


class Overview(AdminView):
    def get(self, request):
        rows = CyberDocument.objects.exclude(state__in=HIDDEN)
        totals = rows.order_by().values('kind', 'folder_id').annotate(
            total=Count('pk'), ready=Count('pk', filter=Q(active=True, state='READY') & valid_period()))
        extra = CyberLibraryLink.objects.filter(document__in=rows).values('kind', 'folder_id').annotate(
            total=Count('pk'), ready=Count('pk', filter=Q(document__active=True, document__state='READY') & valid_period('document__')))
        return Response(dict(groups=[*totals, *extra], unique=rows.count(), root_unique=rows.filter(
            Q(folder=None) | Q(pk__in=CyberLibraryLink.objects.filter(folder=None).values('document_id'))
        ).count(), scopes=dict(CyberFolder.objects.values_list('pk', 'scope')),
                             trash=CyberDocument.objects.filter(state__in=('TRASHED', 'DELETE_PENDING')).count(),
                             pending=rows.filter(state='QUEUED').count(),
                             failed=rows.filter(state='FAILED').count()))


class DocumentContent(AdminView):
    def get(self, request, document_id, mode):
        from .views import page_args
        row = CyberDocument.objects.exclude(state__in=HIDDEN).filter(pk=document_id).first()
        if not row:
            raise NotFound()
        if request.query_params.get('revision', str(row.revision)) != str(row.revision):
            raise ApiError('REVISION_CONFLICT', folders.VERSION_CONFLICT_MESSAGE, 409)
        if mode == 'chunks':
            page, size = page_args(request)
            rows = row.chunks.filter(revision=row.revision).order_by('chunk_no')
            return Response(dict(count=rows.count(), results=list(rows.values(
                'id', 'chunk_no', 'locator', 'dimension', 'text')[(page-1)*size:page*size])))
        if mode == 'text':
            from .parsers import extract
            path = file_path(row)
            if not path.is_file() or path.suffix not in ('.docx', '.txt'):
                raise NotFound()
            try:
                return Response({'text': extract(path, docx_text_only=True)[0][1]},
                                headers={'Cache-Control': 'private, no-store'})
            except Exception as exc:
                raise ApiError('NO_TEXT', '无法提取正文，请下载原文件查看', 422) from exc
        if mode != 'original':
            raise NotFound()
        path = file_path(row)
        mime = {'.txt': 'text/plain; charset=utf-8', '.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg', '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
        if not path.is_file() or path.suffix not in mime:
            raise NotFound()
        result = FileResponse(path.open('rb'), content_type=mime[path.suffix], as_attachment=True,
                              filename=f'document-{row.pk}{path.suffix}')
        result['Cache-Control'] = 'private, no-store'
        result['X-Content-Type-Options'] = 'nosniff'
        return result


class TestRetrieval(AdminView):
    def post(self, request):
        data = request.data
        if not isinstance(data, dict):
            raise ApiError('INVALID_QUERY', '请求格式不正确')
        q, kind, key = data.get('q'), data.get('kind'), data.get('document_id')
        if kind not in (*KINDS, 'ALL') or not isinstance(q, str) or not 1 <= len(q.strip()) <= 500:
            raise ApiError('INVALID_QUERY', '请选择知识库，输入 1 至 500 字的问题')
        active = CyberDocument.objects.filter(valid_period(), state='READY', active=True)
        if kind != 'ALL':
            active = active.filter(library_filter(kind))
        if key is not None and (type(key) is not int or not 0 < key < 2**63 or not active.filter(pk=key).exists()):
            raise ApiError('DOCUMENT_INVALID', '该资料不在所选知识库或不可检索')
        start = time.monotonic()
        try:
            hits, seen = [], set()
            for domain in KINDS if kind == 'ALL' else [kind]:
                if key and not active.filter(library_filter(domain), pk=key).exists():
                    continue
                for hit in rag.search(q.strip(), kind=domain, document_id=key):
                    identity = (hit.document_id, hit.revision, hit.locator, hit.text)
                    if identity not in seen:
                        hits.append((domain, hit))
                        seen.add(identity)
        except providers.ProviderError as exc:
            if str(exc) == 'INDEX_MODEL_MISMATCH':
                raise ApiError('INDEX_MODEL_MISMATCH', '索引与检索模型不一致，请核对后台和处理任务的向量模型配置', 503) from exc
            raise ApiError('RETRIEVAL_FAILED', '检索失败，请检查向量服务与索引配置', 503) from exc
        results = []
        for domain, hit in hits:
            row = active.filter(library_filter(domain), pk=hit.document_id, revision=hit.revision).first()
            if row is None or (key is not None and key != row.pk):
                continue
            chunks = row.chunks.filter(revision=row.revision, locator=hit.locator)
            chunks = chunks.filter(pk__in=hit.chunk_ids) if hit.article else chunks.filter(text=hit.text)
            first = chunks.order_by('chunk_no').first()
            if first:
                results.append(dict(id=row.pk, title=row.title, revision=row.revision, kind=domain, libraries=list(row.locations()),
                                    chunk_no=first.chunk_no, locator=hit.locator, article=hit.article,
                                    text=hit.text, score=round(hit.score, 4)))
        return Response(dict(results=results, elapsed_ms=round((time.monotonic()-start)*1000)))


def ingestion(row):
    return CyberJob.objects.filter(kind='INGEST', object_id=str(row.pk), revision=row.revision)


class IngestTasks(AdminView):
    def get(self, request):
        from .views import document_out, page_args
        from django.db.models.functions import Cast
        from django.db.models import BigIntegerField
        page, size = page_args(request)
        # INGEST uses decimal document IDs. Compare numbers so MySQL does not
        # compare the column collation with the connection's CAST AS CHAR.
        latest = (CyberJob.objects.filter(kind='INGEST', revision=OuterRef('revision'))
                  .annotate(doc_pk=Cast('object_id', BigIntegerField()))
                  .filter(doc_pk=OuterRef('pk')).order_by('-pk'))
        rows = CyberDocument.objects.select_related('folder').exclude(state__in=HIDDEN).annotate(
            job_id=Subquery(latest.values('id')[:1]), job_state=Subquery(latest.values('state')[:1])
        ).filter(job_id__isnull=False).order_by('-job_id')
        if request.query_params.get('state'):
            rows = rows.filter(job_state=request.query_params['state'])
        count = rows.count()
        items = list(with_chunk_count(rows)[(page-1)*size:page*size])
        jobs = CyberJob.objects.in_bulk([r.job_id for r in items])
        return Response(dict(count=count, results=[
            dict(**document_out(r), job_id=r.job_id, job_state=r.job_state,
                 attempts=jobs[r.job_id].attempts, job_error=jobs[r.job_id].error_code)
            for r in items if r.job_id in jobs]))


def check_format(row, kind):
    if kind == 'CASE' and not row.private_path.lower().endswith(('.docx', '.pdf')):
        raise ApiError('FILE_INVALID', '案件仅支持 PDF 和 DOCX')


def copy_paused(row, kind, folder, created):
    from django.core.files import File
    from .views import save_upload
    if row.state != 'READY':
        raise ApiError('NOT_READY', '仅可复制已解析的资料', 409)
    path = file_path(row)
    if not path.is_file():
        raise NotFound()
    with path.open('rb') as source:
        name = save_upload(File(source, name=path.name), kind)
    created.append(Path(name))
    chunks = list(row.chunks.filter(revision=row.revision))
    from .conf import MAX_CHUNKS
    if not chunks or CyberChunk.objects.count() + len(chunks) > MAX_CHUNKS:
        raise ApiError('INDEX_CAPACITY', '原索引为空或剩余索引容量不足', 409)
    new = CyberDocument.objects.create(
        title=row.title, kind=kind, folder=folder, private_path=name, state='READY',
        active=False, paused=True, source_date=row.source_date, edition=row.edition, note=row.note,
        valid_from=row.valid_from, valid_until=row.valid_until, error_code=row.error_code)
    if row.slicing:
        new.slicing = row.slicing
        new.save(update_fields=['slicing'])
    source = row.sources.filter(revision=row.revision).first()
    if source:
        new.sources.create(revision=new.revision, pages=source.pages)
    for chunk in chunks:
        chunk.pk, chunk.document, chunk.revision = None, new, new.revision
    CyberChunk.objects.bulk_create(chunks, batch_size=100)
    return new


def purge_file(pk, path):
    try:
        delete_history(pk)
        path.unlink(missing_ok=True)
    except OSError:
        # Keep the tombstone visible for an explicit retry, never re-index it.
        return
    CyberDocument.objects.filter(pk=pk, state='DELETE_PENDING').update(state='DELETED', private_path='')


def apply_action(row, action, data, created):
    if action in ('restore', 'purge'):
        if row.state != 'TRASHED' and not (action == 'purge' and row.state == 'DELETE_PENDING'):
            raise ApiError('NOT_TRASHED', '资料不在回收站', 409)
    elif row.state in HIDDEN:
        raise ApiError('DOCUMENT_REMOVED', '资料已移除', 409)
    if action in ('move', 'copy', 'restore'):
        if action != 'restore' and ('folder_id' not in data or 'kind' not in data):
            raise ApiError('INVALID_TARGET', '请选择目标库和目录')
        kind = data.get('kind', row.kind)
        if kind not in KINDS:
            raise ApiError('INVALID_SCOPE', '知识库分类不合法')
        key = folders.resolve_folder_ref(data.get('folder_id', row.folder_id))
        folder = folders.require_folder(key) if key else None
        folders.check_scope(folder, kind)
        check_format(row, kind)
        if action == 'copy':
            return copy_paused(row, kind, folder, created)
        if action == 'restore':
            row.state = row.trash_state
            row.trashed_at, row.trash_state = None, ''
            if row.state == 'PAUSED':
                row.state = 'READY'
            else:
                row.active = row.state == 'READY'
        if kind != row.kind and row.links.exists():
            raise ApiError('SHARED_DOCUMENT', '请通过多库关联调整共享资料所属库', 409)
        row.kind, row.folder = kind, folder
    elif action in ('pause', 'resume'):
        if row.state != 'READY' or (action == 'resume' and not row.chunks.filter(revision=row.revision).exists()):
            raise ApiError('NOT_READY', '请先完成解析', 409)
        row.active = action == 'resume'
        row.paused = not row.active
    elif action == 'trash':
        if row.state == 'QUEUED':
            stop_jobs(row)
        if row.state == 'READY' and not row.active:
            row.paused = True
        row.trash_state = 'PAUSED' if row.state == 'READY' and not row.active else row.state
        row.active, row.state, row.trashed_at = False, 'TRASHED', timezone.now()
    elif action == 'purge':
        if data.get('confirm') != 'PURGE':
            raise ApiError('CONFIRM_REQUIRED', '请确认彻底删除')
        path = file_path(row)
        row.chunks.all().delete()
        row.links.all().delete()
        row.active, row.state, row.folder = False, 'DELETE_PENDING', None
        transaction.on_commit(lambda: purge_file(row.pk, path))
    elif action == 'cancel':
        if row.state != 'QUEUED':
            raise ApiError('JOB_FINISHED', '任务已结束，请刷新', 409)
        stop_jobs(row)
    elif action == 'retry':
        if row.state not in ('FAILED', 'CANCELLED', 'READY'):
            raise ApiError('JOB_BUSY', '已有处理任务', 409)
        if not file_path(row).is_file():
            raise NotFound()
        if CyberJob.objects.filter(state='QUEUED').count() >= MAX_QUEUED:
            raise ApiError('CYBER_CAPACITY', '任务队列已满', 429)
        if row.state == 'READY' and not row.active:
            row.paused = True
        row.revision += 1
        row.state, row.active, row.error_code = 'QUEUED', False, None
        CyberJob.objects.create(kind='INGEST', object_id=str(row.pk), revision=row.revision)
    else:
        raise ApiError('INVALID_ACTION', '操作不支持')
    row.version += 1
    row.save()
    return row


def stop_jobs(row):
    ingestion(row).filter(state__in=('QUEUED', 'RUNNING')).update(state='CANCELLED', lease_until=None)
    row.active, row.state, row.error_code = False, 'CANCELLED', None


class Bulk(AdminView):
    def post(self, request):
        data = request.data
        items = data.get('items') if isinstance(data, dict) else None
        if not isinstance(items, list) or not 1 <= len(items) <= 100 or any(
                not isinstance(i, dict) or type(i.get('id')) is not int or
                not 0 < i['id'] < 2**63 or type(i.get('version')) is not int for i in items):
            raise ApiError('INVALID_BATCH', '请提交 1 至 100 份资料及对应版本')
        versions = {i['id']: i['version'] for i in items}
        action = data.get('action')
        if len(items) != len(versions) or not isinstance(action, str):
            raise ApiError('INVALID_BATCH', '存在重复资料或操作不合法')
        created, ids = [], []
        try:
            with transaction.atomic():
                capacity_lock()
                # Match worker lock order (job before document).
                list(CyberJob.objects.select_for_update().filter(
                    kind='INGEST', object_id__in=list(map(str, versions)),
                    state__in=('QUEUED', 'RUNNING')).order_by('pk').values_list('id', flat=True))
                rows = list(CyberDocument.objects.select_for_update().filter(pk__in=versions).order_by('pk'))
                if len(rows) != len(items) or any(r.version != versions[r.pk] for r in rows):
                    raise ApiError('REVISION_CONFLICT', folders.VERSION_CONFLICT_MESSAGE, 409)
                for row in rows:
                    before = [row.kind, row.folder_id]
                    changed = apply_action(row, action, data, created)
                    ids.append(changed.pk)
                    folders.record_kb_audit(request.user, 'CYBER_DOCUMENT_MOVED' if action == 'move' else 'CYBER_DOCUMENT_' + action.upper(),
                        'cyber_document', changed.pk, {'title': row.title, 'source_id': row.pk,
                        'from': before, 'to': [changed.kind, changed.folder_id]})
        except Exception:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return Response({'ids': ids})


def archive(row, edition):
    from .kb_slicing import source_pages
    if not row.sources.filter(revision=row.revision).exists():
        pages = source_pages(row, row.revision)
        if pages:
            row.sources.create(revision=row.revision, pages=pages)
    row.originals.create(revision=row.revision, private_path=row.private_path,
                         edition=edition, source_date=row.source_date)


def delete_history(pk):
    originals = CyberOriginal.objects.filter(document_id=pk)
    for old in originals:
        try:
            file_path(old).unlink(missing_ok=True)
        except ApiError as exc:
            raise OSError('History file unavailable') from exc
    originals.delete()
    CyberSource.objects.filter(document_id=pk).delete()
    CyberLibraryLink.objects.filter(document_id=pk).delete()


class History(AdminView):
    def get(self, request, document_id):
        row = CyberDocument.objects.exclude(state__in=HIDDEN).filter(pk=document_id).first()
        if not row:
            raise NotFound()
        return Response(dict(revision=row.revision, version=row.version, results=[
            dict(revision=o.revision, edition=o.edition, source_date=o.source_date,
                 archived_at=o.archived_at, format=Path(o.private_path).suffix[1:].upper())
            for o in row.originals.order_by('-revision')
        ]))

    @transaction.atomic
    def post(self, request, document_id):
        data = request.data
        if not isinstance(data, dict) or type(data.get('revision')) is not int or not 0 < data['revision'] < 2**31:
            raise ApiError('INVALID_REVISION', '请选择原件版本')
        capacity_lock()
        row = CyberDocument.objects.select_for_update().exclude(state__in=HIDDEN).filter(pk=document_id).first()
        if not row:
            raise NotFound()
        if folders.parse_expected_version(data.get('expected_version')) != row.version:
            raise ApiError('REVISION_CONFLICT', folders.VERSION_CONFLICT_MESSAGE, 409)
        if row.state == 'QUEUED':
            raise ApiError('JOB_BUSY', '请先等待处理完成或取消当前任务', 409)
        old = row.originals.filter(revision=data['revision']).first()
        if not old or not file_path(old).is_file():
            raise ApiError('FILE_UNAVAILABLE', '历史原件不可用', 409)
        for kind in row.locations():
            check_format(old, kind)
        row.slicing = {}
        row.reviewed_digest = ''
        if CyberJob.objects.filter(state='QUEUED').count() >= MAX_QUEUED:
            raise ApiError('CYBER_CAPACITY', '任务队列已满', 429)
        archive(row, row.edition)
        row.private_path, row.edition, row.source_date = old.private_path, old.edition, old.source_date
        row.revision += 1
        row.version += 1
        row.active, row.state, row.error_code = False, 'QUEUED', None
        source = row.sources.filter(revision=old.revision).first()
        if source:
            row.sources.create(revision=row.revision, pages=source.pages)
        row.save()
        CyberJob.objects.create(kind='INGEST', object_id=str(row.pk), revision=row.revision)
        folders.record_kb_audit(request.user, 'CYBER_DOCUMENT_ROLLBACK', 'cyber_document', row.pk,
                                {'source_revision': old.revision, 'revision': row.revision})
        return Response({'revision': row.revision}, status=202)


class Inspect(AdminView):
    """Bound disk I/O per request. Never return a path or document contents."""
    def get(self, request):
        from .kb_governance import content_digest
        from .views import document_out
        try:
            after = int(request.query_params.get('after', 0))
            if not 0 <= after < 2**63:
                raise ValueError
        except (ValueError, TypeError):
            raise ApiError('INVALID_CURSOR', '巡检位置无效') from None
        rows = CyberDocument.objects.exclude(state__in=HIDDEN).filter(pk__gt=after)
        rows = list(with_chunk_count(rows.select_related('folder')).order_by('pk')[:11])
        results = []
        for row in rows[:10]:
            issues, checksum = [], None
            try:
                path = file_path(row)
                checksum = content_digest(path)
            except (OSError, ApiError):
                issues.append('原件不可读')
            if row.state == 'FAILED':
                issues.append('解析失败')
            if row.state == 'READY' and not row.chunk_count:
                issues.append('缺少切片')
            if row.error_code == 'OCR_PARTIAL':
                issues.append('文字识别不完整')
            if row.validity == 'EXPIRED':
                issues.append('已失效')
            results.append(dict(document=document_out(row), issues=issues, checksum=checksum, reviewed=bool(checksum and checksum == row.reviewed_digest)))
        return Response(dict(results=results, after=rows[9].pk if len(rows)>10 else None),
                        headers={'Cache-Control': 'private, no-store'})
