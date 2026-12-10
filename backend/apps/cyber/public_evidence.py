"""Published text and cached image OCR, with current-document provenance."""
import hashlib
import json
from uuid import UUID
from django.db.models import Q
from apps.content.models import MediaItem
from apps.content.posts import PostService
from apps.content.richtext import extract_media_ids, render_text
from .subjects import aliases, matches, ALIASES
from .performance import update_current

SCAN_LIMIT = 200
EVENT_GROUPS = (('退场', '退出', '交接', '移交'), ('责令', '决定书', '行政命令'),
                ('合同', '解除', '终止'), ('整改', '改正通知书'), ('诉讼', '判决', '裁定'))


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


def snapshot(post, media):
    body = render_text(post.doc or {}).replace('[图片]', '').replace('[视频]', '').strip()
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
        'evidence_version': 2, 'updated_at': str(post.updated_at), 'images': image_rows,
        'body_truncated': len(body) > 3000, 'ocr_unavailable': missing}


def version(row):
    return sha(json.dumps(row, sort_keys=True, ensure_ascii=False))[:24]


def image_refs(row):
    return [{key: value[key] for key in ('media_id', 'sha256', 'text_hash')} for value in row['images']]


def search(query, *, limit, start=None, end=None, subject=False, evidence_query=None):
    rows = PostService.member_queryset()
    if start:
        rows = rows.filter(published_at__date__gte=start)
    if end:
        rows = rows.filter(published_at__date__lte=end)
    subject_terms=next((group for group in ALIASES if any(name in query for name in group)),aliases(query.split()[0] if query.split() else query))
    followup=subject and query not in subject_terms
    terms = subject_terms if subject else tuple(dict.fromkeys(
        [query] + [query[i:i+2] for i in range(len(query)-1) if query[i:i+2].isalpha()]))[:40]
    condition = Q(pk__in=[])
    for term in terms:
        for field in ('title', 'doc', 'search_index__body_text', 'search_index__ocr_text', 'media_links__media__text__text'):
            condition |= Q(**{field + '__icontains': term})
        condition |= Q(doc__icontains=json.dumps(term, ensure_ascii=True)[1:-1])
    candidates = list(rows.filter(condition).distinct().order_by('-published_at', '-pk')[:SCAN_LIMIT + 1])
    truncated = len(candidates) > SCAN_LIMIT
    candidates = candidates[:SCAN_LIMIT]
    media = media_map(candidates)
    ranked = []
    topic = query if followup else evidence_query or query
    event_terms = set(word for group in EVENT_GROUPS if any(word in topic for word in group) for word in group)
    for post in candidates:
        row = snapshot(post, media)
        searchable = row['title'] + '\n' + row['text']
        if subject and not any(term in searchable for term in subject_terms):
            continue
        if not subject and not any(term in searchable for term in terms):
            continue
        score = sum(3 if word in row['title'] else 1 for word in event_terms if word in searchable)
        # Administrative orders about the requested event outrank incidental mentions.
        if not followup and event_terms & {'退出', '退场'} and any(word in searchable for word in ('责令', '决定书')):
            score += 12
            if '决定书' in row['title'] or ('责令' in row['title'] and '退出' in row['title']):
                score += 12
        ranked.append((score, post.published_at, post.pk, row))
    ordered=sorted(ranked,key=lambda x:x[:3],reverse=True)
    if followup:
        # Reserve the first slot for the latest event-bearing publication, not a long older judgment.
        recent=[entry for entry in ranked if entry[0]>0]
        if recent:
            newest=max(recent,key=lambda x:(x[1],x[2]))
            ordered=[newest]+[entry for entry in ordered if entry[2]!=newest[2]]
    selected = [entry[3] for entry in ordered[:limit]]
    update_current(method='body_ocr_relevance', candidate_count=len(candidates), scan_limit=SCAN_LIMIT,
        query_hash=sha(query), ranking_mode='followup' if followup else 'primary',
        truncated=truncated, ocr_image_count=sum(len(r['images']) for r in selected),
        references=[{'post_id': r['id'], 'evidence_hash': version(r), 'images': image_refs(r)} for r in selected])
    return selected
