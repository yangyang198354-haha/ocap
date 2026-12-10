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


_VECTOR_CACHE = {}
_VECTOR_CACHE_LIMIT = 64


def clear_vector_cache():
    _VECTOR_CACHE.clear()


def _query_vector(parts):
    """同一问题被多个专家复用时避免重复调用嵌入服务。"""
    key = (providers.fingerprint(), tuple(parts))
    vector = _VECTOR_CACHE.get(key)
    if vector is not None:
        return vector
    vectors = providers.embed(parts)
    if len({len(v) for v in vectors}) != 1:
        raise providers.ProviderError("EMBEDDING_INVALID")
    vector = providers.normalize([sum(v[index] for v in vectors) / len(vectors) for index in range(len(vectors[0]))])
    if len(_VECTOR_CACHE) >= _VECTOR_CACHE_LIMIT:
        _VECTOR_CACHE.clear()
    _VECTOR_CACHE[key] = vector
    return vector


@audited('knowledge_search', kind='query', actor='tool')
def search(query: str, kind: str | None = None, limit: int = 5, *,
           start: date | None = None, end: date | None = None) -> list[Hit]:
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
        coverage = sum(term.lower() in row.text.lower() for term in terms) / max(1, len(terms))
        if not terms or (score < minimum_cosine and (len(terms) < 2 or coverage < minimum_coverage)):
            continue
        cosine = score
        score = 0.7 * score + 0.3 * coverage
        entry = (score, row.pk, Hit(row.document_id, row.revision, row.locator, row.text, score, row.document.source_date, cosine, coverage))
        if key not in best or entry[:2] > best[key][:2]:
            best[key] = entry
    hits = [entry[2] for entry in sorted(best.values(), reverse=True)[:limit]]
    update_current(references=[{'document_id': hit.document_id, 'revision': hit.revision, 'locator': hit.locator} for hit in hits])
    return hits
