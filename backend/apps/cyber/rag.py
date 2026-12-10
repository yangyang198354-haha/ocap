"""MOD-403 / IFC-415: bounded cosine search over published revisions."""
import json
import struct
import re
from dataclasses import dataclass
from datetime import date

from django.db.models import F

from . import providers
from .models import CyberChunk
from .conf import MAX_CHUNKS, retrieval_thresholds
from .performance import audited, update_current


@dataclass(frozen=True)
class Hit:
    document_id: int
    revision: int
    locator: str
    text: str
    score: float
    source_date: date | None
    cosine: float = 0.0
    coverage: float = 0.0
    title: str = ''
    article: str = ''
    chunk_ids: tuple = ()
    excerpt_hash: str = ''


_VECTOR_CACHE = {}
_VECTOR_CACHE_LIMIT = 64


def clear_vector_cache():
    _VECTOR_CACHE.clear()


def _query_vector(parts):
    """同一问题被多个专家复用时避免重复调用嵌入服务。"""
    from .contracts import current_budget
    budget = current_budget.get()
    if budget:
        with budget.retrieval_lock:
            return _cached_vector(parts, budget.query_vectors)
    return _cached_vector(parts, _VECTOR_CACHE)


def _cached_vector(parts, cache):
    key = (providers.fingerprint(), tuple(parts))
    vector = cache.get(key)
    if vector is not None:
        return vector
    vectors = providers.embed(parts)
    if len({len(v) for v in vectors}) != 1:
        raise providers.ProviderError("EMBEDDING_INVALID")
    vector = providers.normalize([sum(v[index] for v in vectors) / len(vectors) for index in range(len(vectors[0]))])
    if len(cache) >= _VECTOR_CACHE_LIMIT:
        cache.clear()
    cache[key] = vector
    return vector


@audited('knowledge_search', kind='query', actor='tool')
def search(query: str, kind: str | None = None, limit: int = 5, *,
           start: date | None = None, end: date | None = None, exact_subject: str | None = None) -> list[Hit]:
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 2000 or not 1 <= limit <= 5 or kind not in (None, "GENERAL", "CASE", "LAW"):
        raise ValueError("SEARCH_INPUT_INVALID")
    if any(value is not None and type(value) is not date for value in (start, end)) or (start and end and start > end):
        raise ValueError("SEARCH_INPUT_INVALID")
    parts = [query.strip()[offset:offset + 800] for offset in range(0, len(query.strip()), 800)]
    update_current(source=kind or 'GENERAL', storage='CyberChunk', method='database_and_application_similarity',
                   limit=limit, scan_limit=MAX_CHUNKS, start=str(start) if start else None,
                   end=str(end) if end else None, candidate_count=0, truncated=False)
    rows = CyberChunk.objects.filter(document__active=True, document__state="READY", revision=F("document__revision"))
    if kind:
        rows = rows.filter(document__kind=kind)
    if start:
        rows = rows.filter(document__source_date__gte=start)
    if end:
        rows = rows.filter(document__source_date__lte=end)
    if not rows.exists():
        return []
    vector = _query_vector(parts)
    best = {}
    law_rows = {}
    from .passages import FOCUS, passages, digest
    focus = [term for term in FOCUS if term in query]
    withdrawal = any(term in query for term in ('退场', '退出', '交接', '移交'))
    if withdrawal:
        focus = list(FOCUS)
    minimum_cosine, minimum_coverage = retrieval_thresholds()
    update_current(minimum_cosine=minimum_cosine, minimum_coverage=minimum_coverage)
    fingerprint = providers.fingerprint()
    terms = set(re.findall(r'[A-Za-z0-9]{2,}|[\u4e00-\u9fff]{2}', query)) - {'什么', '如何', '请问', '最近', '一下', '这个', '那个'}
    scanned = 0
    for row in rows.select_related("document").order_by('pk')[:MAX_CHUNKS + 1].iterator(chunk_size=100):
        if scanned == MAX_CHUNKS:
            update_current(truncated=True)
            break
        scanned += 1
        update_current(candidate_count=scanned)
        key = (row.document_id, row.revision, row.locator)
        if row.model_fingerprint != fingerprint or row.dimension != len(vector):
            raise providers.ProviderError("INDEX_MODEL_MISMATCH")
        if len(row.embedding) != row.dimension * 4:
            raise providers.ProviderError("INDEX_DIMENSION_MISMATCH")
        stored = providers.normalize(list(struct.unpack("<" + "f" * row.dimension, bytes(row.embedding))))
        if len(stored) != len(vector):
            raise providers.ProviderError("INDEX_DIMENSION_MISMATCH")
        score = sum(a * b for a, b in zip(vector, stored))
        from .subjects import matches
        if exact_subject and not matches(exact_subject, row.text + '\n' + row.document.title):
            continue
        coverage = sum(term.lower() in row.text.lower() for term in terms) / max(1, len(terms))
        if kind == 'LAW' and focus:
            law_rows.setdefault(key, []).append((row, score))
        if not terms or (score < minimum_cosine and (len(terms) < 2 or coverage < minimum_coverage)):
            continue
        cosine = score
        score = 0.7 * score + 0.3 * coverage
        entry = (score, row.pk, Hit(row.document_id, row.revision, row.locator, row.text, score, row.document.source_date, cosine, coverage, row.document.title))
        if key not in best or entry[:2] > best[key][:2]:
            best[key] = entry
    if law_rows:
        article_hits = []
        headed = set()
        for key, entries in law_rows.items():
            for article, text, ids in passages([row for row, _ in entries]):
                headed.add(key)
                matches = sum(term in text for term in focus)
                if not matches:
                    continue
                if withdrawal and not any(term in text for term in ('退场', '退出', '交接')):
                    continue
                row = entries[0][0]
                cosine = max(score for chunk, score in entries if chunk.pk in ids)
                coverage = matches / len(focus)
                score = .7 * cosine + .3 * coverage
                if withdrawal:
                    refusal = '拒' in query and '拒' in text and any(term in text for term in ('退出', '退场', '交接'))
                    score = .5 * cosine + .2 * coverage + .3 * bool(refusal)
                article_hits.append(Hit(row.document_id, row.revision, row.locator, text, score,
                    row.document.source_date, cosine, coverage, row.document.title, article, tuple(ids), digest(text)))
        # Prefer topic clauses; generic document-level overlap must not reintroduce irrelevant laws.
        for key in headed:
            best.pop(key, None)
        per_doc = {}
        selected = []
        for hit in sorted(article_hits, key=lambda h: (-h.score, h.document_id, h.article)):
            if per_doc.get(hit.document_id, 0) < 3:
                selected.append(hit)
                per_doc[hit.document_id] = per_doc.get(hit.document_id, 0) + 1
        hits = (selected + [entry[2] for entry in sorted(best.values(), reverse=True)])[:limit]
    else:
        hits = [entry[2] for entry in sorted(best.values(), reverse=True)[:limit]]
    update_current(references=[{'document_id': hit.document_id, 'revision': hit.revision, 'locator': hit.locator,
        **({'article': hit.article, 'chunk_ids': list(hit.chunk_ids), 'excerpt_hash': hit.excerpt_hash} if hit.article else {})} for hit in hits])
    return hits
