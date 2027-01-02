"""Admin knowledge lab. Only explicit benchmark cases affect retrieval statistics."""
import os
import time
from collections import defaultdict
from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.utils import timezone
from rest_framework.response import Response

from apps.accounts.models import User
from apps.core.errors import ApiError, NotFound
from . import kb_admin as kb, rag
from .conf import MAX_QUEUED, NOTICE_VERSION, orchestration_config
from .jobs import capacity_lock
from .kb_folders import record_kb_audit
from .models import (
    CyberBenchmark, CyberChunk, CyberDocument, CyberJob, CyberLabDecision, CyberLabRun,
    CyberQuestion, CyberSession,
)
from .permissions import eligible

TERMS = {
    'GENERAL': ('管理规约', '业主大会议事规则', '业主委员会工作规则', '小区公约', '小区管理制度'),
    'CASE': ('起诉状', '答辩状', '判决书', '证据清单', '裁定书', '诉讼请求'),
    'LAW': ('民法典', '国务院令', '物业管理条例', '法律法规', '司法解释', '人民代表大会常务委员会'),
}


def positive(data, key):
    value = data.get(key)
    if type(value) is not int or not 0 < value < 2**63:
        raise ApiError('INVALID_PARAMETER', '请选择有效记录')
    return value


def domain(data):
    if data.get('kind') not in kb.KINDS:
        raise ApiError('INVALID_SCOPE', '请选择测试专家')
    return data['kind']


def query(data):
    text = data.get('query')
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 500:
        raise ApiError('INVALID_QUERY', '请输入 1 至 500 字的问题')
    return text.strip()


def audit(admin, action, key):
    record_kb_audit(admin, 'CYBER_LAB_ACTION', 'cyber_lab', key, {'operation': action})


def test_user():
    key = os.environ.get('CYBER_LAB_USER_ID', '')
    if not key.isascii() or not key.isdigit() or len(key) > 18:
        return None
    member = User.objects.filter(pk=int(key)).first()
    return member if member and eligible(member) else None


def independent_route(question):
    from .routing import RouteAction, RoutePlan
    kind = question.budget['lab_kind']
    run = CyberLabRun.objects.filter(question=question, question__session__hidden=True,
                                     mode='single', kind=kind).exists()
    if not run or kind not in kb.KINDS:
        raise ValueError('DELEGATION_DENIED')
    action = {'GENERAL': 'knowledge', 'CASE': 'case', 'LAW': 'legal'}[kind]
    return RoutePlan([RouteAction(action, kind, question.question)])


def record_hits(question, spec, item):
    # Capture retrieval separately from the references surviving publication.
    if spec.action.domain not in kb.KINDS:
        return
    hits = [dict({k: s.get(k) for k in ('source_id', 'kind', 'locator', 'article')},
                 title=item.get('labels', {}).get(s['source_id'], ''))
            for s in item['sources'][:5]]
    with transaction.atomic():
        run = CyberLabRun.objects.select_for_update().get(question=question)
        run.retrieval = [r for r in run.retrieval if r['task'] != spec.id]
        run.retrieval.append(dict(task=spec.id, kind=spec.action.domain, hits=hits))
        run.save(update_fields=['retrieval'])


def runs(admin):
    return CyberLabRun.objects.filter(admin=admin, question__session__hidden=True,
                                      question__expires_at__gt=timezone.now()).select_related('question')


@transaction.atomic
def start(admin, data):
    from .live_stream import notify_question_ready
    mode = data.get('mode')
    if mode not in ('single', 'full'):
        raise ApiError('INVALID_MODE', '请选择测试模式')
    text = query(data)
    kind = domain(data) if mode == 'single' else ''
    user = test_user()
    if not user:
        raise ApiError('LAB_UNAVAILABLE', '请配置已具备赛博宇宙权限的专用测试账号', 409)
    capacity_lock()
    if runs(admin).filter(question__state__in=['QUEUED', 'RUNNING']).exists():
        raise ApiError('LAB_BUSY', '已有测试执行中，请查看最近测试', 409)
    if CyberJob.objects.filter(kind='QUESTION', state__in=['QUEUED', 'RUNNING']).count() >= MAX_QUEUED:
        raise ApiError('CYBER_CAPACITY', '任务队列已满', 429)
    config = dict(orchestration_config(), lab_run=True, lab_kind=kind)
    session = CyberSession.objects.create(user=user, hidden=True)
    q = CyberQuestion.objects.create(user=user, session=session, question=text, notice_version=NOTICE_VERSION,
                                     client_request_id=uuid4(), budget=config,
                                     deadline_at=timezone.now() + timedelta(seconds=config['deadline']))
    CyberLabRun.objects.create(question=q, admin=admin, mode=mode, kind=kind)
    CyberJob.objects.create(kind='QUESTION', object_id=str(q.pk))
    audit(admin, mode, q.pk)
    submitted = timezone.now().timestamp()
    transaction.on_commit(lambda: notify_question_ready(q.pk, submitted))
    return Response({'id': q.pk}, status=202)


class Run(kb.AdminView):
    def get(self, request, question_id):
        run = runs(request.user).filter(pk=question_id).first()
        if not run:
            raise NotFound()
        from .sessions import approved_text, valid_turn
        q = run.question
        member = test_user()
        if not member or member.pk != q.user_id:
            raise ApiError('LAB_UNAVAILABLE', '原测试账号已失效，无法读取此次结果', 409)
        if q.state == 'COMPLETE' and not valid_turn(member, q):
            raise ApiError('SOURCE_REVOKED', '引用资料或访问范围已变化，请重新测试', 409)
        timings = defaultdict(int)
        for stage, elapsed in q.traces.filter(tool='stage_duration').values_list('stage', 'elapsed_ms'):
            timings[stage] += elapsed
        stages, citations, code = {}, [], None
        events = list(q.events.only('type', 'payload').order_by('seq'))
        answer = approved_text(events) if q.state == 'COMPLETE' else ''
        for entry in events:
            typ, event = entry.type, entry.payload
            if typ == 'process' and event.get('kind') == 'stage':
                stages[event['stage']] = event['status']
            if typ == 'error':
                code = event.get('code')
                if event.get('stage'):
                    stages[event['stage']] = q.state
            if q.state == 'COMPLETE':
                if typ == 'sources':
                    citations = [{k: s.get(k) for k in ('source_id', 'kind', 'article', 'locator', 'title')}
                                 for s in event.get('sources', [])]
        from .performance import audits_for
        audits = audits_for(q) if q.state not in ('QUEUED', 'RUNNING') else []
        last = audits[-1] if audits else {}
        # Publication is timed by the worker audit, outside the stage traces.
        for operation in last.get('operations', []):
            if operation.get('kind') == 'stage' and operation.get('stage') == 'publish':
                if operation.get('elapsed_ms') is not None:
                    timings['publish'] = operation['elapsed_ms']
        if q.state == 'COMPLETE':
            stages['publish'] = 'COMPLETE'
        review = [d['code'] for d in last.get('decisions', [])
                  if d.get('stage') == 'review' and d['code'] != 'stage_duration']
        tasks = [{k: t.get(k) for k in ('id', 'expert', 'domain', 'skill', 'status', 'error_code')}
                 for t in q.orchestration.get('tasks', [])]
        return Response(dict(id=q.pk, mode=run.mode, kind=run.kind, state=q.state, query=q.question,
                             outcome=q.outcome, code=code, review=review,
                             total_ms=last.get('total_ms'), timings=timings, stages=stages, tasks=tasks,
                             answer=answer, citations=citations, retrieval=run.retrieval,
                             deadline=q.deadline_at), headers={'Cache-Control': 'private, no-store'})


def current_docs():
    return CyberDocument.objects.exclude(state__in=kb.HIDDEN)


def reason(row, doc):
    if not doc:
        return '原件缺失或已移入回收站'
    if row.kind not in doc.locations():
        return '未关联目标库'
    if doc.state != 'READY':
        return '索引未就绪'
    if doc.validity != 'CURRENT':
        return '不在有效期内'
    if not doc.active:
        return '已暂停检索'
    if row.result.get('version') != doc.version or row.result.get('revision') != doc.revision:
        return '资料已变化，待复测'
    return '未进入前五，检查切片与关键词'


def overview(admin):
    first = CyberChunk.objects.filter(document_id=OuterRef('pk'), revision=OuterRef('revision')).order_by('chunk_no')
    # Read one bounded preview per document, never transfer vectors or full originals.
    from django.db.models.functions import Substr
    docs = {d.pk: d for d in current_docs().prefetch_related('links').annotate(
        intro=Subquery(first.annotate(sample=Substr('text', 1, 600)).values('sample')[:1])).order_by('pk')}
    decisions = {(r.target, r.kind, r.action): r.version for r in CyberLabDecision.objects.all()}
    cases, missed = [], defaultdict(int)
    for row in CyberBenchmark.objects.filter(archived=False).order_by('pk'):
        doc = docs.get(row.target)
        if row.checked_at and not row.result['rank']:
            missed[row.target, row.kind] += 1
        stale = bool(row.checked_at and (not doc or row.result.get('version') != doc.version
                     or row.result.get('revision') != doc.revision
                     or row.result.get('validity') != doc.validity))
        cases.append(dict(id=row.pk, kind=row.kind, query=row.query, target=row.target, stale=stale,
                          title=doc.title if doc else row.title, version=row.version,
                          checked_at=row.checked_at, previous=row.previous_rank, result=row.result,
                          reason=reason(row, doc) if row.target else '尚未收录原件', task=bool(row.result.get('task')) or (row.target, row.kind, 'task') in decisions))
    suggestions, choices = [], []
    for pk, doc in docs.items():
        locations = doc.locations()
        choices.append(dict(id=pk, title=doc.title, version=doc.version, locations=locations))
        if doc.state != 'READY':
            continue
        for kind, terms in TERMS.items():
            if kind in locations or (kind == 'CASE' and not doc.private_path.lower().endswith(('.pdf', '.docx'))):
                continue
            title = [w for w in terms if w in doc.title]
            body = [w for w in terms if w in (doc.intro or '')]
            n = missed[pk, kind]
            if not (title or body or n):
                continue
            suggestions.append(dict(target=pk, kind=kind, title=doc.title, version=doc.version,
                                    title_terms=title, body_terms=body, missed=n,
                                    ignored=decisions.get((pk, kind, 'ignore')) == doc.version))
    suggestions.sort(key=lambda r: (r['ignored'], -r['missed'], not r['title_terms'], r['target']))
    history = [dict(id=r.pk, mode=r.mode, kind=r.kind, query=r.question.question,
                    state=r.question.state, created_at=r.question.created_at)
               for r in runs(admin).order_by('-question__created_at')[:15]]
    available = {k: sum(d.state == 'READY' and d.active and d.validity == 'CURRENT' and
                        k in d.locations() for d in docs.values()) for k in kb.KINDS}
    return Response(dict(cases=cases, docs=choices, suggestions=suggestions, history=history,
                         counts=available, configured=bool(test_user())), headers={'Cache-Control': 'private, no-store'})

def check_version(row, data):
    if positive(data, 'version') != row.version:
        raise ApiError('REVISION_CONFLICT', '记录已变化，请刷新重试', 409)


def benchmark(admin, data):
    key = positive(data, 'id')
    row = CyberBenchmark.objects.filter(pk=key, archived=False).first()
    if not row:
        raise NotFound()
    check_version(row, data)
    if not row.target:
        raise ApiError('TARGET_REQUIRED', '请补录并指定目标文档后再评测', 409)
    expected = CyberDocument.objects.filter(pk=row.target).values_list('version', 'revision').first()
    started = time.monotonic()
    try:
        hits = rag.search(row.query, kind=row.kind, limit=5)
    except Exception:
        raise ApiError('RETRIEVAL_FAILED', '检索服务异常，未覆盖上次评测结果', 503) from None
    elapsed = round((time.monotonic() - started) * 1000)
    with transaction.atomic():
        row = CyberBenchmark.objects.select_for_update().get(pk=key)
        check_version(row, data)
        docs = {d.pk: d for d in CyberDocument.objects.select_for_update().filter(
            pk__in={row.target, *(h.document_id for h in hits)}).order_by('pk').prefetch_related('links')}
        target = docs.get(row.target)
        if expected != ((target.version, target.revision) if target else None):
            raise ApiError('REVISION_CONFLICT', '评测时原件已变更，请复测', 409)
        evidence = []
        for h in hits:
            doc = docs.get(h.document_id)
            if not (doc and doc.revision == h.revision and doc.state == 'READY' and doc.active
                    and doc.validity == 'CURRENT' and row.kind in doc.locations()):
                raise ApiError('REVISION_CONFLICT', '命中来源发生变化，请复测', 409)
            evidence.append(dict(id=doc.pk, title=doc.title, locator=h.locator, revision=h.revision))
        rank = next((i for i, h in enumerate(evidence, 1) if h['id'] == row.target), 0)
        row.previous_rank = row.result.get('rank')
        row.checked_at = timezone.now()
        row.version += 1
        row.result = dict(rank=rank, hits=evidence, elapsed_ms=elapsed, validity=target.validity if target else None,
                          version=target.version if target else None, revision=target.revision if target else None)
        row.save()
        if rank and not CyberBenchmark.objects.filter(target=row.target, kind=row.kind, archived=False,
                                                      result__rank=0).exists():
            CyberLabDecision.objects.filter(target=row.target, kind=row.kind, action='task').delete()
        audit(admin, 'benchmark', key)
    return Response(row.result)


@transaction.atomic
def manage(admin, data):
    action = data.get('action')
    capacity_lock()
    if action in ('add', 'edit', 'archive'):
        if action == 'add':
            row = CyberBenchmark()
        else:
            row = CyberBenchmark.objects.select_for_update().filter(pk=positive(data, 'id'), archived=False).first()
            if not row:
                raise NotFound()
            check_version(row, data)
            row.version += 1
        if action == 'archive':
            row.archived = True
        else:
            row.query, row.kind = query(data), domain(data)
            if data.get('target') is None:
                title = data.get('title')
                if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200:
                    raise ApiError('INVALID_TITLE', '请输入缺失资料的名称')
                row.target, row.title = 0, title.strip()
            else:
                doc = current_docs().filter(pk=positive(data, 'target')).first()
                if not doc:
                    raise NotFound()
                row.target, row.title = doc.pk, doc.title
            row.result, row.checked_at, row.previous_rank = {}, None, None
            if CyberBenchmark.objects.filter(archived=False, kind=row.kind, query=row.query,
                                             target=row.target).exclude(pk=row.pk).exists():
                raise ApiError('DUPLICATE_CASE', '相同评测题已存在', 409)
        row.save()
        key = row.pk
    elif action in ('ignore', 'restore', 'task'):
        if action == 'task' and data.get('target') == 0:
            missing = CyberBenchmark.objects.select_for_update().filter(pk=positive(data, 'id'), target=0,
                                                                         archived=False).first()
            if not missing:
                raise NotFound()
            check_version(missing, data)
            missing.result = {'task': True}
            missing.version += 1
            missing.save()
            audit(admin, action, missing.pk)
            return Response(dict(id=missing.pk))
        key, kind = positive(data, 'target'), domain(data)
        version = 1
        if action != 'task':
            doc = current_docs().filter(pk=key).first()
            if not doc:
                raise NotFound()
            check_version(doc, data)
            version = doc.version
        elif not CyberBenchmark.objects.filter(target=key, kind=kind, archived=False, result__rank=0).exists():
            raise ApiError('GAP_CLOSED', '该缺口已不存在', 409)
        if action == 'restore':
            CyberLabDecision.objects.filter(target=key, kind=kind, action='ignore').delete()
        else:
            CyberLabDecision.objects.update_or_create(target=key, kind=kind, action=action,
                                                      defaults={'version': version})
    else:
        raise ApiError('INVALID_ACTION', '未知操作')
    audit(admin, action, key)
    return Response(dict(id=key))


class Lab(kb.AdminView):
    def get(self, request):
        return overview(request.user)

    def post(self, request):
        data = request.data
        if not isinstance(data, dict):
            raise ApiError('INVALID_REQUEST', '参数格式错误')
        if data.get('action') == 'run':
            return start(request.user, data)
        if data.get('action') == 'benchmark':
            return benchmark(request.user, data)
        return manage(request.user, data)
