"""MOD-402 / IFC-411: explicit read-only business adapters."""
from django.db.models import Q
import re
import hashlib
import json
from datetime import date

from .permissions import require_eligible
from .finance_intent import LEDGER_TOOLS
from .performance import audited, update_current


def title_filter(query):
    terms = re.findall(r"[A-Za-z0-9]{2,30}", query)
    terms += [query[index:index + 2] for index in range(len(query) - 1) if all('\u4e00' <= char <= '\u9fff' for char in query[index:index + 2])]
    condition = Q(pk__in=[])
    for term in list(dict.fromkeys(terms))[:40]:
        condition |= Q(title__icontains=term)
    return condition


@audited('business_query', kind='query', actor='tool')
def query_skill(user, name, query='', limit=20, *, action='search', start=None, end=None, exact_subject=False, evidence_query=None):
    require_eligible(user)
    if not isinstance(query, str) or len(query) > 2000 or type(limit) is not int or not 1 <= limit <= 20 or action not in ('search', 'recent', 'history') or any(value is not None and type(value) is not date for value in (start, end)) or (start and end and start > end):
        raise ValueError("SKILL_INPUT_INVALID")
    update_current(source=name, method=action, limit=limit,
                   start=str(start) if start else None, end=str(end) if end else None,
                   access_scope='current_user' if name == 'my_claims' else 'member_visible')
    # [CODE: backend/apps/content/views_member.py:27]
    if name == "public_info":
        if action == 'search':
            from .public_evidence import search
            return search(query, limit=limit, start=start, end=end, subject=exact_subject, evidence_query=evidence_query)
        from apps.content.posts import PostService
        rows = PostService.member_queryset()
        if start:
            rows = rows.filter(published_at__date__gte=start)
        if end:
            rows = rows.filter(published_at__date__lte=end)
        rows = list(rows.order_by('-published_at', '-pk')[:limit])
        # 列表类查询同样提供 OCR 快照，避免专家因图片公告不可读而反复补查导致超时。
        from .public_evidence import media_map, snapshot
        media = media_map(rows)
        return [{**snapshot(row, media), 'evidence_version': 2} for row in rows]
    # [CODE: backend/apps/resolutions/views.py:92]
    if name == "resolutions":
        from apps.resolutions.models import Resolution
        rows = Resolution.objects.filter(Q(status__in=["APPROVED", "REJECTED"]) | Q(status="PENDING", approval_mode="HALF_MAJORITY"))
        if action == 'search':
            rows = rows.filter(title_filter(query))
        if start:
            rows = rows.filter(decided_at__date__gte=start)
        if end:
            rows = rows.filter(decided_at__date__lte=end)
        return list(rows.order_by('-decided_at', '-pk').values("id", "title", "content", "status", "decided_at")[:limit])
    if name in LEDGER_TOOLS or (name == 'my_claims' and re.search(r'借款|预借', query) and re.search(r'余额|未核销|未结清|未结算', query)):
        from .finance import query_rows
        return query_rows(user, name, query, start, end)
    # [CODE: backend/apps/ledger/views.py:169]
    if name == "finance_summary":
        from apps.ledger.models import LedgerReport
        from .temporal import report_period, report_evidence
        rows = LedgerReport.objects.all()
        if start:
            rows = rows.filter(year__gte=start.year)
        if end:
            rows = rows.filter(year__lte=end.year)
        result = []
        for report in rows.order_by('-year', '-quarter', '-pk').iterator():
            first, last = report_period(report)
            if (start and last < start) or (end and first > end):
                continue
            result.append(report_evidence(report))
            if len(result) == limit:
                break
        return result
    # [CODE: backend/apps/claims/views.py:235]
    if name == "my_claims":
        from apps.claims.models import Claim
        rows = Claim.objects.filter(submitter=user)
        types = [kind for pattern, kind in [('报销','REIMBURSEMENT'),('借款|预借','ADVANCE'),('核销|结算','SETTLEMENT')]
                 if re.search(pattern, query)]
        if types:
            rows = rows.filter(type__in=types)
        if start:
            rows = rows.filter(occurred_on__gte=start)
        if end:
            rows = rows.filter(occurred_on__lte=end)
        return list(rows.order_by('-occurred_on', '-pk').values("id", "type", "amount", "reason", "status", "occurred_on")[:limit])
    raise ValueError("SKILL_NOT_ALLOWED")


def business_version(row, name):
    if name == 'public_info' and row.get('evidence_version') == 2:
        from .public_evidence import version
        return version(row)
    if name == 'finance_summary':
        # Derived period annotations do not revoke otherwise unchanged legacy answers.
        row = {key: value for key, value in row.items() if key not in ('period_start', 'period_end', 'period_notice')}
    from django.apps import apps
    label = {'public_info': 'content.ContentPost', 'resolutions': 'resolutions.Resolution', 'my_claims': 'claims.Claim', 'finance_summary': 'ledger.LedgerReport'}[name]
    model = apps.get_model(label)
    fields = {field.name for field in model._meta.concrete_fields}
    stamps = [field for field in ('updated_at', 'revision', 'generated_at', 'stale') if field in fields]
    snapshot = model.objects.filter(pk=row['id']).values(*stamps).first()
    return hashlib.sha256(json.dumps({'row': row, 'version': snapshot}, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:24]


def business_source(name, row):
    from .public_evidence import image_refs
    if name in LEDGER_TOOLS or (name == 'my_claims' and 'locator' in row):
        from .finance import reference
        return reference(name, row)
    title = row.get('title') or row.get('name') or row.get('reason') or row.get('type')
    if name in ('finance_summary','my_claims'):
        title = '财务报表' if name == 'finance_summary' else '本人申请'
    url = {'public_info': f'/info/{row["id"]}', 'resolutions': f'/resolutions/{row["id"]}'}.get(name)
    return {'source_id': f'biz:{name}:{row["id"]}:{business_version(row, name)}', 'kind': name,
            'locator': str(row['id']), 'source_date': str(row.get('source_date') or row.get('decided_at') or row.get('occurred_on') or '') or None,
            'title': str(title)[:120] if title else None, 'url': url,
            **({'evidence_version': 2, 'images': image_refs(row)}
               if name == 'public_info' and row.get('evidence_version') == 2 else {})}


@audited('validate_sources', actor='source_validator')
def validate_sources(user, sources, *, lock=False):
    """Validate actual tool snapshots, including current business ACL and content."""
    require_eligible(user)
    update_current(reference_count=len(sources), locking=lock)
    from .models import CyberDocument, valid_period
    validated = []
    # One fresh document read and one fresh chunk read per boundary, including publish.
    ids = set()
    plain_ids, plain_locators, clause_ids = set(), set(), set()
    for source in sources:
        parts = source['source_id'].split(':')
        if parts[0] != 'biz':
            try:
                ident, revision = map(int, parts)
                ids.add(ident)
                from .passages import valid_reference
                if not valid_reference(source):
                    raise ValueError()
                if source.get('article'):
                    clause_ids.update(source['chunk_ids'])
                else:
                    plain_ids.add(ident)
                    plain_locators.add(source['locator'])
            except (ValueError, TypeError, KeyError):
                raise ValueError('SOURCE_REVOKED') from None
    docs = CyberDocument.objects.filter(valid_period(), pk__in=ids, active=True, state='READY')
    if lock:
        docs = docs.select_for_update()
    documents = {doc.pk: doc for doc in docs} if ids else {}
    from .models import CyberChunk
    chunks_by_doc = {}
    if ids:
        from django.db.models import F
        chunk_rows = CyberChunk.objects.filter(Q(document_id__in=plain_ids, locator__in=plain_locators) | Q(pk__in=clause_ids),
            document_id__in=ids, revision=F('document__revision')).only(
                'id', 'document_id', 'revision', 'locator', 'chunk_no', 'text').order_by('document_id', 'chunk_no')
        if lock:
            chunk_rows = chunk_rows.select_for_update()
        for chunk in chunk_rows:
            chunks_by_doc.setdefault(chunk.document_id, []).append(chunk)
    public_ids = {int(s['source_id'].split(':')[2]) for s in sources
                  if s['source_id'].startswith('biz:public_info:') and s.get('evidence_version') == 2}
    public_rows, public_media = {}, {}
    if public_ids:
        from apps.content.posts import PostService
        from .public_evidence import media_map
        rows = PostService.member_queryset().filter(pk__in=public_ids)
        if lock:
            rows = rows.select_for_update()
        public_rows = {row.pk: row for row in rows}
        public_media = media_map(list(public_rows.values()), lock=lock)
    for source in sorted(sources, key=lambda value: value['source_id']):
        try:
            from .passages import valid_reference
            if not valid_reference(source):
                raise ValueError()
            parts = source['source_id'].split(':')
            if parts[0] != 'biz':
                document_id, revision = map(int, parts)
                doc = documents.get(document_id)
                chunks = [c for c in chunks_by_doc.get(document_id, []) if c.revision == revision and c.locator == source['locator']]
                if not doc or doc.revision != revision or (doc.kind != source['kind'] and not doc.links.filter(kind=source['kind']).exists()) or not chunks:
                    raise ValueError()
                from .passages import valid_reference, passages, digest
                if not valid_reference(source):
                    raise ValueError()
                if source.get('article'):
                    chunks = [c for c in chunks if c.pk in source['chunk_ids']]
                    if len(chunks) != len(source['chunk_ids']) or not any(
                        article == source['article'] and digest(text) == source['excerpt_hash']
                        for article, text, _ in passages(chunks)):
                        raise ValueError()
            else:
                _, name, object_id, version = parts
                if name in LEDGER_TOOLS or (name == 'my_claims' and str(source.get('locator')).startswith('F1:')):
                    from .finance import validate
                    validate(user, source, lock=lock)
                    validated.append(source)
                    continue
                object_id = int(object_id)
                if name == 'public_info':
                    from apps.content.posts import PostService
                    if source.get('evidence_version') == 2:
                        from .public_evidence import snapshot, image_refs
                        row = public_rows.get(object_id)
                        value = snapshot(row, public_media) if row else None
                        # Previously delivered v2 snapshots covered the first 3000
                        # characters only. New long-body references bind the full hash.
                        if value and 'body_hash' in value and business_version(value, name) != version:
                            value.pop('body_hash')
                        if value is not None and image_refs(value) != source.get('images'):
                            raise ValueError()
                    else:
                        rows = PostService.member_queryset()
                        if lock:
                            rows = rows.select_for_update()
                        row = rows.filter(pk=object_id).first()
                        value = {'id': row.pk, 'title': row.title, 'text': PostService.summary(row, 2000), 'source_date': str(row.published_at)} if row else None
                elif name == 'resolutions':
                    from apps.resolutions.models import Resolution
                    rows = Resolution.objects.filter(Q(status__in=['APPROVED', 'REJECTED']) | Q(status='PENDING', approval_mode='HALF_MAJORITY'))
                    if lock:
                        rows = rows.select_for_update()
                    value = rows.filter(pk=object_id).values('id', 'title', 'content', 'status', 'decided_at').first()
                elif name == 'my_claims':
                    from apps.claims.models import Claim
                    rows = Claim.objects.filter(submitter=user)
                    if lock:
                        rows = rows.select_for_update()
                    value = rows.filter(pk=object_id).values('id', 'type', 'amount', 'reason', 'status', 'occurred_on').first()
                elif name == 'finance_summary':
                    from apps.ledger.models import LedgerReport
                    from .temporal import report_evidence
                    rows = LedgerReport.objects
                    if lock:
                        rows = rows.select_for_update()
                    row = rows.filter(pk=object_id).first()
                    value = report_evidence(row) if row else None
                else:
                    raise ValueError()
                if value is None or business_version(value, name) != version or source['kind'] != name:
                    raise ValueError()
            validated.append(source)
        except (ValueError, TypeError, KeyError):
            raise ValueError('SOURCE_REVOKED') from None
    return validated
