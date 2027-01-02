"""Administration of one shared original. Preview never submits a provider job."""
import hashlib
import json

from django.db import transaction
from rest_framework.response import Response

from apps.core.errors import ApiError, NotFound
from apps.core.models import AuditLog
from . import kb_admin as kb, kb_folders as folders
from .conf import MAX_CHUNKS, MAX_QUEUED
from .jobs import capacity_lock
from .kb_slicing import pieces, sections, source_pages
from .models import CyberDocument, CyberLibraryLink, CyberJob, CyberChunk


def change_links(doc, locations):
    if not isinstance(locations, dict) or not locations or not set(locations) <= set(kb.KINDS):
        raise ApiError('INVALID_SCOPE', '请至少选择一个有效知识库')
    for kind, key in locations.items():
        kb.check_format(doc, kind)
        if key is not None:
            if type(key) is not int or not 0 < key < 2**63:
                raise ApiError('INVALID_FOLDER', '目标目录无效')
            folders.check_scope(folders.require_folder(key), kind)
    previous = doc.locations()
    # Old clients keep a single primary location. Promote a remaining location
    # when the administrator explicitly removes the former primary.
    if doc.kind not in locations:
        doc.kind = next(k for k in kb.KINDS if k in locations)
    doc.folder_id = locations[doc.kind]
    doc.links.all().delete()
    CyberLibraryLink.objects.bulk_create([
        CyberLibraryLink(document=doc, kind=k, folder_id=v)
        for k, v in locations.items() if k != doc.kind
    ])
    return {'before': previous, 'after': locations}


def config_for(data, items):
    mode = data.get('mode')
    if mode not in ('article', 'chapter', 'paragraph'):
        raise ApiError('INVALID_MODE', '请选择切片方式')
    ids = {item['id'] for item in items}
    result = {'mode': mode}
    for key in ('cut', 'skip'):
        values = data.get(key, [])
        if not isinstance(values, list) or len(values) > len(ids) or not all(
                isinstance(v, str) and v in ids for v in values):
            raise ApiError('INVALID_SECTION', '条文已变化，请刷新后再试', 409)
        result[key] = sorted(set(values))
    return result


def content_digest(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(131072), b''):
            digest.update(part)
    return digest.hexdigest()


def preview(doc, data):
    pages = source_pages(doc, doc.revision)
    items = sections(pages)
    config = config_for(data, items)
    parts = pieces(items, config)
    token = hashlib.sha256(json.dumps([doc.revision, pages, config], ensure_ascii=False).encode()).hexdigest()
    return pages, config, dict(sections=items, chunks=parts, token=token)


class Governance(kb.AdminView):
    def get(self, request, document_id):
        doc = CyberDocument.objects.exclude(state__in=kb.HIDDEN).filter(pk=document_id).first()
        if not doc:
            raise NotFound()
        if request.query_params.get('logs'):
            logs = AuditLog.objects.filter(object_type='cyber_document', object_id=str(doc.pk),
                                           action__startswith='CYBER_DOCUMENT_').order_by('-pk')
            return Response({'results': list(logs.values('action', 'actor_label', 'occurred_at', 'result')[:100])})
        try:
            revision = int(request.query_params.get('revision', doc.revision))
        except ValueError:
            raise NotFound() from None
        if not 0 < revision < 2**31 or (revision != doc.revision and not doc.originals.filter(revision=revision).exists()):
            raise NotFound()
        items = sections(source_pages(doc, revision))
        if not items:
            raise ApiError('TEXT_UNAVAILABLE', '此版本没有可用正文，无法对比', 409)
        return Response({'sections': items}, headers={'Cache-Control': 'private, no-store'})

    @transaction.atomic
    def post(self, request, document_id):
        data = request.data
        if not isinstance(data, dict):
            raise ApiError('INVALID_ACTION', '参数无效')
        action = data.get('action')
        rows = CyberDocument.objects.exclude(state__in=kb.HIDDEN)
        if action != 'preview':
            capacity_lock()
            rows = rows.select_for_update()
        doc = rows.filter(pk=document_id).first()
        if not doc:
            raise NotFound()
        if doc.version != folders.parse_expected_version(data.get('expected_version')):
            raise ApiError('REVISION_CONFLICT', folders.VERSION_CONFLICT_MESSAGE, 409)
        if action == 'links':
            detail = change_links(doc, data.get('locations'))
        elif action == 'reviewed':
            try:
                digest = content_digest(kb.file_path(doc))
            except OSError:
                raise ApiError('FILE_UNAVAILABLE', '无法读取原件', 409) from None
            if digest != data.get('checksum'):
                raise ApiError('REVISION_CONFLICT', '原件已更改，请重新巡检', 409)
            doc.reviewed_digest = digest
            detail = {'revision': doc.revision}
        elif action in ('preview', 'slicing'):
            if doc.state != 'READY':
                raise ApiError('NOT_READY', '请先完成解析', 409)
            pages, config, result = preview(doc, data)
            if action == 'preview':
                return Response(result, headers={'Cache-Control': 'private, no-store'})
            if not result['chunks'] or data.get('token') != result['token']:
                raise ApiError('INVALID_PREVIEW', '请重新预览，并至少保留一个切片', 409)
            if CyberJob.objects.filter(state='QUEUED').count() >= MAX_QUEUED or (
                    CyberChunk.objects.exclude(document=doc).count() + len(result['chunks']) > MAX_CHUNKS):
                raise ApiError('CYBER_CAPACITY', '队列或索引容量不足', 409)
            doc.revision += 1
            doc.slicing = config
            doc.sources.create(revision=doc.revision, pages=pages)
            doc.active, doc.state = False, 'QUEUED'
            CyberJob.objects.create(kind='INGEST', object_id=str(doc.pk), revision=doc.revision)
            detail = dict(mode=config['mode'], count=len(result['chunks']), excluded=len(config['skip']))
        else:
            raise ApiError('INVALID_ACTION', '不支持的操作')
        doc.version += 1
        doc.save()
        folders.record_kb_audit(request.user, 'CYBER_DOCUMENT_' + action.upper(), 'cyber_document', doc.pk, detail)
        return Response({'version': doc.version, 'revision': doc.revision}, status=202 if action=='slicing' else 200)
