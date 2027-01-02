"""Published text and cached image OCR, with current-document provenance."""
import hashlib
import json
import re
from uuid import UUID
from django.core.exceptions import FieldError
from django.db.models import Q
from apps.content.models import MediaItem
from apps.content.posts import PostService
from apps.content.richtext import extract_media_ids, render_text
from .subjects import aliases, ALIASES
from .performance import update_current
from . import relevance
from .temporal import committee_activity

SCAN_LIMIT = 200
EVENT_GROUPS = (('退场', '退出', '交接', '移交'), ('责令', '决定书', '行政命令'),
                ('合同', '解除', '终止'), ('整改', '改正通知书'), ('诉讼', '判决', '裁定'))
_FULLTEXT_STATE = {'available': None}


def _condition(terms, fulltext_ids=None):
    condition = Q(pk__in=[])
    for term in terms:
        for field in ('title', 'doc', 'media_links__media__text__text'):
            condition |= Q(**{field + '__icontains': term})
        condition |= Q(doc__icontains=json.dumps(term, ensure_ascii=True)[1:-1])
        if fulltext_ids is None:
            condition |= Q(search_index__body_text__icontains=term) | Q(search_index__ocr_text__icontains=term)
    if fulltext_ids is not None:
        # 原生 ngram MATCH 命中集合，替代正文与 OCR 缓存列的 LIKE 全表扫描。
        condition |= Q(search_index__post_id__in=fulltext_ids)
    return condition


def _match_ids(term):
    """原生 MATCH AGAINST：Django 5.2 未注册 search lookup，但 ngram 索引可直接用 SQL 命中。"""
    from django.db import connection
    from apps.content.models import ContentPostSearch
    table = ContentPostSearch._meta.db_table
    sql = (f'SELECT post_id FROM {table} WHERE MATCH(body_text) AGAINST(%s IN NATURAL LANGUAGE MODE)'
           f' UNION SELECT post_id FROM {table} WHERE MATCH(ocr_text) AGAINST(%s IN NATURAL LANGUAGE MODE)')
    with connection.cursor() as cursor:
        cursor.execute(sql, [term, term])
        return [row[0] for row in cursor.fetchall()]


def _title_candidates(rows, keys):
    """Resolve a distinctive document title before scanning every attachment."""
    if len(keys) < 3:
        return None
    titles = rows.order_by('-published_at', '-pk').values_list('pk', 'title')[:2001]
    matches = [(sum(term in title.lower() for term in keys), pk) for pk, title in titles]
    if len(matches) > 2000:
        return None
    best = max((n for n, _ in matches), default=0)
    if best < max(3, len(keys) * .2):
        return None
    ids = [pk for count, pk in matches if count >= max(3, .72 * best)]
    if len(ids) > 12:
        return None
    return list(rows.filter(pk__in=ids).order_by('-published_at', '-pk'))


def _fresh_candidates(rows, terms):
    from django.db import DatabaseError, connection
    if connection.vendor == 'mysql' and _FULLTEXT_STATE['available'] is not False:
        try:
            result = list(rows.filter(_condition(terms, _match_ids(' '.join(terms)))).distinct().order_by('-published_at', '-pk')[:SCAN_LIMIT + 1])
            _FULLTEXT_STATE['available'] = True
            return result
        except (DatabaseError, FieldError):
            # 索引未建或 ngram 不可用：回退 LIKE 路径，功能不受影响。
            _FULLTEXT_STATE['available'] = False
    return list(rows.filter(_condition(terms)).distinct().order_by('-published_at', '-pk')[:SCAN_LIMIT + 1])


def _candidates(rows, keys, terms, by_title, query=''):
    preferred = _title_candidates(rows, keys) if by_title else None
    if not preferred:
        return _fresh_candidates(rows, terms)
    # A distinctive title is sufficient only if the body also answers the
    # distinguishing terms. Otherwise an unrelated headline can hide the answer.
    if len(preferred) == 1:
        post = preferred[0]
        extra = [key for key in keys if key not in post.title.lower()]
        body = _body(post).lower()
        if sum(key in body for key in extra) >= max(3, len(extra) * .4):
            return preferred
    # For image-only notices check the current attachments before scanning the
    # full feed. A stale OCR index alone cannot justify stopping the search.
    if len(preferred) <= 3 and not any(_body(p) for p in preferred):
        strong = [p for p in preferred if sum(k in p.title.lower() for k in keys) >= max(5, .4 * len(keys))]
        media = media_map(strong)
        for post in strong:
            row = snapshot(post, media)
            if not row['images']:
                continue
            text = '\n'.join(img['text'] for img in row['images'])
            if sum(k in text.lower() for k in keys) < max(4, len(keys) * .3):
                continue
            # Missing attachments are still disclosed in snapshot(). Only a
            # positive, local match on a verified image can narrow a count lookup.
            numeric = re.search(r'多少|几名|几人', query)
            if row['ocr_unavailable'] and not numeric:
                continue
            if numeric and not any(_quantity_match(img['text'], query, keys, bool(row['ocr_unavailable']))
                                   for img in row['images']):
                continue
            return preferred
    return list({p.pk: p for p in preferred + _fresh_candidates(rows, terms)}.values())


def _quantity_match(text, query, keys, incomplete):
    unit = '元' if re.search(r'钱|金额|费用|补贴|单价', query) else '名|人|个|户|位|元'
    for match in re.finditer(r'[\d一二三四五六七八九十百千万]+(?:\.\d+)?\s*(?:' + unit + ')', text):
        window = text[max(0, match.start()-100):match.end()+100].lower()
        if sum(k in window for k in keys) >= max(4, len(keys) * (.5 if incomplete else .3)):
            return True
    return False


def _late_excerpt(text, terms):
    """Return one original window around a late match, never concatenate separated quotes."""
    if len(text) <= 3000:
        return ''
    lower = text.lower()
    positions = {lower.find(term.lower(), 2990) for term in terms if term}
    positions.discard(-1)
    if not positions:
        return ''
    offsets = sorted({max(0, pos - 100) for pos in positions})
    best = max(offsets, key=lambda start: sum(key.lower() in lower[start:start + 320] for key in terms))
    return text[best:best + 320]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def media_map(posts, *, lock=False):
    ids = set()
    for post in posts:
        for value in extract_media_ids(post.doc or {}):
            try:
                ids.add(UUID(str(value)))
            except ValueError:
                continue
    rows = MediaItem.objects.filter(pk__in=ids, state='SAVED', media_type='IMAGE').select_related('text')
    if lock:
        rows = rows.select_for_update()
    return {str(row.pk): row for row in rows} if ids else {}


def _body(post):
    return render_text(post.doc or {}).replace('[图片]', '').replace('[视频]', '').strip()


def snapshot(post, media, *, body=None):
    if body is None:
        body = _body(post)
    image_rows, missing = [], 0
    seen = set()
    for value in extract_media_ids(post.doc or {}):
        ident = str(value)
        if ident in seen:
            continue
        seen.add(ident)
        row = media.get(ident)
        cache = getattr(row, 'text', None) if row else None
        if not (row and cache and cache.state == 'READY' and cache.sha256 == row.sha256
                and len(row.sha256) == 64 and cache.text.strip()):
            missing += 1
            continue
        # Whole OCR evidence is bounded; truncation is explicit, never a complete original.
        text = cache.text.strip()
        image_rows.append({'media_id': ident, 'sha256': row.sha256, 'text_hash': sha(text),
            'text': text[:3000], 'truncated': len(text) > 3000})
        if len(image_rows) >= 40:
            break
    text = body[:3000]
    if image_rows:
        text += '\n图片文字（OCR识别，可能存在错字；公告发布日期不等于决定落款或送达日期）：\n'
        text += '\n'.join(f"[图片 {r['media_id']}]" + ('（文字超过限额，仅纳入部分）' if r['truncated'] else '') + f"\n{r['text']}" for r in image_rows)
    if len(body) > 3000:
        text += '\n公告正文超过限额，仅纳入部分。'
    if missing:
        text += f'\n另有{missing}项媒体未取得有效图片文字，不能据此认定其没有相关内容。'
    return {'id': post.pk, 'title': post.title, 'text': text, 'source_date': str(post.published_at),
        **({'body_hash': sha(body)} if len(body) > 3000 else {}),
        'evidence_version': 2, 'updated_at': str(post.updated_at), 'images': image_rows,
        'body_truncated': len(body) > 3000, 'ocr_unavailable': missing}


def version(row):
    # Derived prompt annotations must not revoke historical v2 source references.
    return sha(json.dumps({k:v for k,v in row.items() if k not in ('date_evidence', 'matched_passages', 'activity_incomplete')},
                          sort_keys=True, ensure_ascii=False))[:24]


def image_refs(row):
    return [{key: value[key] for key in ('media_id', 'sha256', 'text_hash')} for value in row['images']]


def search(query, *, limit, start=None, end=None, subject=False, evidence_query=None):
    rows = PostService.member_queryset()
    if start:
        rows = rows.filter(published_at__date__gte=start)
    if end:
        rows = rows.filter(published_at__date__lte=end)
    names = next((group for group in ALIASES if any(name in query for name in group)), ())
    subject_terms = names or aliases(query.split()[0] if query.split() else query)
    followup = subject and query not in subject_terms
    keys = relevance.terms(query, public=True)
    activity = not subject and start and end and committee_activity(query)
    groups = () if subject or names else relevance.concepts(query)
    terms = subject_terms if subject else (names + relevance.expanded_terms(keys, groups) or (query,))
    from .contracts import current_budget
    budget=current_budget.get()
    by_title = (not subject and not names and
                any(word in query for word in ('通知', '公告', '声明', '答复', '纪要', '公示', '通告')) and
                not any(word in query for group in EVENT_GROUPS for word in group))
    if activity:
        terms = ('业主委员会', '业委会')
    cache_key=(tuple(terms),str(start),str(end),by_title,bool(activity))
    cacheable=budget and getattr(budget,'execution_user',None) is not None
    cached=budget.publication_catalogs.get(cache_key) if cacheable else None
    fresh = _candidates(rows, keys, terms, by_title and not activity, query)
    signature=[(post.pk,post.updated_at) for post in fresh]
    cache_hit=False
    if cached and cached[0]==signature:
        from .skills import validate_sources,business_source
        # Fresh ACL, current doc, image and OCR checks remain mandatory on reuse.
        try:
            validate_sources(budget.execution_user,[business_source('public_info',r) for r in cached[3]])
            candidates,media=cached[1],cached[2]
            cache_hit=True
        except ValueError as error:
            if str(error)!='SOURCE_REVOKED': raise
    if not cache_hit:
        candidates=fresh
    truncated = len(signature) > SCAN_LIMIT
    candidates = candidates[:SCAN_LIMIT]
    if not cache_hit: media = media_map(candidates)
    ranked, snapshots = [], []
    topic = query if followup else evidence_query or query
    event_terms = set(word for group in EVENT_GROUPS if any(word in topic for word in group) for word in group)
    for post in candidates:
        body = _body(post)
        row = snapshot(post, media, body=body)
        snapshots.append(row)
        # Exclude generated OCR disclaimers and media identifiers from topic matches.
        excerpts = [_late_excerpt(body, terms)]
        for img in row['images']:
            if img['truncated']:
                excerpts.append(_late_excerpt(media[img['media_id']].text.text.strip(), terms))
        excerpts = list(dict.fromkeys(part for part in excerpts if part))
        if excerpts:
            row['matched_passages'] = sorted(excerpts, key=lambda part: -sum(k in part for k in terms))[:2]
        body = '\n'.join([body[:3000], *(img['text'] for img in row['images']), *row.get('matched_passages', [])])
        searchable = row['title'] + '\n' + body
        if activity:
            if any(term in searchable for term in terms):
                ranked.append((0, post.published_at, post.pk, row))
            continue
        if subject and not any(term in searchable for term in subject_terms):
            continue
        score = sum(3 if word in row['title'] else 1 for word in event_terms if word in searchable)
        if not subject:
            if names and not any(name in searchable for name in names):
                continue
            overlap, title_overlap = relevance.coverage(keys, body, row['title'])
            concept, title_match = relevance.concept_coverage(groups, body, row['title'])
            # A generic maintenance verb alone is not evidence about a facility.
            if groups and all(group[0] == '检修' for group in groups):
                concept = 0.
            if len(groups) > 1 and concept < 1 and not overlap:
                continue
            if concept and (len(groups) >= 2 or title_match or overlap):
                overlap = max(overlap, .65 * concept + .35 * overlap)
            if not names and query not in searchable and (not overlap or
                    (len(keys) >= 6 and overlap * len(keys) < 1.99 and not event_terms)):
                continue
            body_overlap, _ = relevance.coverage(keys, body, '')
            score += 12 * overlap + 5 * title_overlap + 5 * body_overlap
        # Administrative orders about the requested event outrank incidental mentions.
        if not followup and event_terms & {'退出', '退场'} and any(word in searchable for word in ('责令', '决定书')):
            score += 12
            if '决定书' in row['title'] or ('责令' in row['title'] and '退出' in row['title']):
                score += 12
        ranked.append((score, post.published_at, post.pk, row))
    ordered=sorted(ranked,key=lambda x:x[:3],reverse=True)
    if not subject and not event_terms and ordered and ordered[0][0] >= 10:
        # A clear topic match should not pull in unrelated notices sharing one pair.
        ordered = [entry for entry in ordered if entry[0] >= .35 * ordered[0][0]]
    if followup:
        # Reserve the first slot for the latest event-bearing publication, not a long older judgment.
        recent=[entry for entry in ranked if entry[0]>0]
        if recent:
            newest=max(recent,key=lambda x:(x[1],x[2]))
            ordered=[newest]+[entry for entry in ordered if entry[2]!=newest[2]]
    selected = [entry[3] for entry in ordered[:limit]]
    if activity and (truncated or len(ordered) > limit):
        selected = [dict(row, activity_incomplete=True) for row in selected]
    from .evidence_dates import extract
    selected=[{**row,**({'date_evidence':dates} if (dates:=extract(row,media)) else {})} for row in selected]
    if cacheable and (cache_key in budget.publication_catalogs or len(budget.publication_catalogs)<8):
        budget.publication_catalogs[cache_key]=(signature,candidates,media,snapshots)
    update_current(method='body_ocr_relevance', candidate_count=len(candidates), scan_limit=SCAN_LIMIT,
        query_hash=sha(query), ranking_mode='followup' if followup else 'primary',cache_hit=cache_hit,
        truncated=truncated, ocr_image_count=sum(len(r['images']) for r in selected),
        references=[{'post_id': r['id'], 'evidence_hash': version(r), 'images': image_refs(r)} for r in selected])
    dated=[row for row in selected if row.get('date_evidence')]
    if dated:
        from .skills import business_source
        from .evidence_dates import audit_facts
        update_current(date_facts=audit_facts([{**row['date_evidence'],'source_id':business_source('public_info',row)['source_id']} for row in dated]))
    return selected
