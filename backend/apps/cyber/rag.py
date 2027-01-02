"""MOD-403 / IFC-415: bounded cosine search over published revisions."""
import re
import struct
import threading
from dataclasses import dataclass
from datetime import date

from django.db.models import F

from . import providers, relevance
from .models import CyberChunk, CyberDocument, valid_period, library_filter
from django.utils import timezone
from .conf import MAX_CHUNKS, rag_cache_enabled, retrieval_thresholds
from .performance import audited, update_current

try:
    import numpy as np
except ImportError:  # pragma: no cover - 缺少 numpy 时退回逐行点积
    np = None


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


class _CachedDocument:
    __slots__ = ('title', 'source_date')

    def __init__(self, title, source_date):
        self.title = title
        self.source_date = source_date


class _CachedRow:
    __slots__ = ('pk', 'document_id', 'revision', 'chunk_no', 'text', 'locator', 'document')

    def __init__(self, pk, document_id, revision, chunk_no, text, locator, document):
        self.pk, self.document_id, self.revision = pk, document_id, revision
        self.chunk_no, self.text, self.locator, self.document = chunk_no, text, locator, document


@dataclass(frozen=True)
class _Corpus:
    matrix: object
    rows: tuple
    truncated: bool


_CORPUS_CACHE = {}
_CORPUS_LOCK = threading.Lock()


def clear_vector_cache():
    _VECTOR_CACHE.clear()


def clear_corpus_cache(*args, **kwargs):
    with _CORPUS_LOCK:
        _CORPUS_CACHE.clear()


def _corpus_signature(kind):
    from django.db.models import Count, Max
    documents = CyberDocument.objects.filter(valid_period(), active=True, state='READY')
    if kind:
        documents = documents.filter(library_filter(kind))
    value = documents.aggregate(docs=Count('pk'), revision=Max('revision'), updated=Max('updated_at'))
    return (timezone.localdate(), value['docs'], value['revision'], value['updated'])


def _build_corpus(kind, fingerprint, dimension):
    rows = CyberChunk.objects.filter(valid_period('document__'), document__active=True, document__state='READY',
                                     revision=F('document__revision'))
    if kind:
        rows = rows.filter(library_filter(kind, 'document__'))
    rows = rows.select_related('document').only(
        'document__title', 'document__source_date', 'revision', 'chunk_no', 'text',
        'locator', 'embedding', 'dimension', 'model_fingerprint').order_by('pk')[:MAX_CHUNKS + 1]
    meta, vectors, documents, truncated = [], [], {}, False
    for row in rows.iterator(chunk_size=100):
        if len(meta) >= MAX_CHUNKS:
            truncated = True
            break
        if row.model_fingerprint != fingerprint or row.dimension != dimension:
            raise providers.ProviderError('INDEX_MODEL_MISMATCH')
        if len(row.embedding) != row.dimension * 4:
            raise providers.ProviderError('INDEX_DIMENSION_MISMATCH')
        # Decode directly into contiguous numeric storage instead of building
        # a Python float and validating it in a loop for every component.
        if not 1 <= dimension <= 16384:
            raise providers.ProviderError('EMBEDDING_INVALID')
        stored = np.frombuffer(row.embedding, dtype='<f4').astype(np.float64)
        norm = np.linalg.norm(stored)
        if not np.isfinite(norm) or not norm:
            raise providers.ProviderError('EMBEDDING_INVALID')
        stored /= norm
        document = documents.get(row.document_id)
        if document is None:
            document = _CachedDocument(row.document.title, row.document.source_date)
            documents[row.document_id] = document
        meta.append(_CachedRow(row.pk, row.document_id, row.revision, row.chunk_no,
                               row.text, row.locator, document))
        vectors.append(stored)
    matrix = np.asarray(vectors, dtype=np.float64) if vectors else np.empty((0, dimension), dtype=np.float64)
    return _Corpus(matrix, tuple(meta), truncated)


def _corpus(kind, fingerprint, dimension):
    """进程内矩阵缓存；签名变化（文档修订、发布状态、删除）时重建。

    原地 UPDATE chunk 文本不会改变签名，生产侧统一走 ingest 重建。
    """
    if kind is None or np is None or not rag_cache_enabled():
        return None
    key = (dimension, fingerprint)
    cached = _CORPUS_CACHE.get(kind)
    if cached and cached[0] == (*_corpus_signature(kind), *key):
        return cached[1]
    with _CORPUS_LOCK:
        signature = (*_corpus_signature(kind), *key)
        cached = _CORPUS_CACHE.get(kind)
        if cached and cached[0] == signature:
            return cached[1]
        corpus = _build_corpus(kind, fingerprint, dimension)
        _CORPUS_CACHE[kind] = (signature, corpus)
        return corpus


def _query_vector(parts):
    """同一问题被多个专家复用时避免重复调用嵌入服务。"""
    from .contracts import current_budget
    budget = current_budget.get()
    if budget:
        # Only identical queries wait for one another. The map lives for one
        # bounded execution, never across users or embedding configurations.
        key = (providers.fingerprint(), tuple(parts))
        with budget.retrieval_lock:
            lock = budget.vector_locks.setdefault(key, threading.Lock())
        with lock:
            if key not in budget.query_vectors:
                budget.query_vectors[key] = _embed_vector(parts)
            return budget.query_vectors[key]
    return _cached_vector(parts, _VECTOR_CACHE)


def _cached_vector(parts, cache):
    key = (providers.fingerprint(), tuple(parts))
    vector = cache.get(key)
    if vector is not None:
        return vector
    vector = _embed_vector(parts)
    if len(cache) >= _VECTOR_CACHE_LIMIT:
        cache.clear()
    cache[key] = vector
    return vector


def _embed_vector(parts):
    vectors = providers.embed(parts)
    if not vectors or len({len(v) for v in vectors}) != 1:
        raise providers.ProviderError("EMBEDDING_INVALID")
    return providers.normalize([sum(v[index] for v in vectors) / len(vectors) for index in range(len(vectors[0]))])


def _case_query(query):
    """Remove search/display instructions only, keeping parties, dates and the issue."""
    if not re.search(r'传票|判决书|裁定书|起诉状', query):
        return query
    clean = re.sub(r'^(?:请)?(?:帮我)?(?:查询|检索|查找|查看)?(?:已上传的)?', '', query)
    clean = re.sub(r'哪份(?:案件)?材料涉及|哪一份涉及|(?:裁定|判决)结果是什么', ' ', clean)
    clean = re.sub(r'[，。；？,?](?:请)?(?:不列|不要|不提供|不显示)(?:当事人|个人)(?:身份)?信息[。？?]?$','',clean)
    return re.sub(r'[，？,?\s]+', ' ', clean).strip() or query


def _case_bonus(query, title, text):
    """Reward matching document type and the requested acts in the same passage."""
    kinds = [word for word in ('传票', '判决书', '裁定书', '起诉状', '调解书') if word in query]
    if not kinds:
        return 0.
    if not any(word in title or word in text[:100] for word in kinds):
        return 0.
    facts = [word for word in ('移交','返还','撤诉','开庭','应到事项','物业服务合同纠纷','诉讼请求') if word in query]
    return .09 + (.18 * sum(word in text for word in facts) / len(facts) if facts else 0.)


def _hybrid_order(entries, limit):
    """Bound each ranked list before fusion. Keep the calibrated score for tie breaks."""
    from heapq import nlargest
    depth = 4 * limit
    semantic = nlargest(depth, entries, key=lambda e: (e[2].cosine, e[0], e[1]))
    lexical = nlargest(depth, (e for e in entries if e[2].coverage),
                       key=lambda e: (e[2].coverage, e[0], e[1]))
    ranks = {}
    pool = {}
    for channel in (semantic, lexical):
        for rank, entry in enumerate(channel, 1):
            key = entry[1]
            pool[key] = entry
            ranks[key] = ranks.get(key, 0) + 1 / (10 + rank)
    return [entry[2] for entry in sorted(pool.values(),
            key=lambda e: (e[0] + ranks[e[1]], e[1]), reverse=True)]


@audited('knowledge_search', kind='query', actor='tool')
def search(query: str, kind: str | None = None, limit: int = 5, *,
           start: date | None = None, end: date | None = None, exact_subject: str | None = None, document_id: int | None = None) -> list[Hit]:
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 2000 or not 1 <= limit <= 5 or kind not in (None, "GENERAL", "CASE", "LAW"):
        raise ValueError("SEARCH_INPUT_INVALID")
    if any(value is not None and type(value) is not date for value in (start, end)) or (start and end and start > end):
        raise ValueError("SEARCH_INPUT_INVALID")
    if kind == 'CASE' and not exact_subject:
        query = _case_query(query)
    parts = [query.strip()[offset:offset + 800] for offset in range(0, len(query.strip()), 800)]
    update_current(source=kind or 'GENERAL', storage='CyberChunk', method='database_and_application_similarity',
                   limit=limit, scan_limit=MAX_CHUNKS, start=str(start) if start else None,
                   end=str(end) if end else None, candidate_count=0, truncated=False)
    rows = CyberChunk.objects.filter(valid_period('document__'), document__active=True, document__state="READY", revision=F("document__revision"))
    if kind:
        rows = rows.filter(library_filter(kind, 'document__'))
    if document_id is not None:
        rows = rows.filter(document_id=document_id)
    if start:
        rows = rows.filter(document__source_date__gte=start)
    if end:
        rows = rows.filter(document__source_date__lte=end)
    best = {}
    law_rows = {}
    from .passages import focus_terms, passages, digest, article_key
    from .thesaurus import ARTICLE_RE, extract_law_names
    requested_articles = {article_key(a) for a in ARTICLE_RE.findall(query)} if kind == 'LAW' else set()
    law_names = extract_law_names(query) if kind == 'LAW' else []
    # A regulation cited in another document's preamble is not that regulation.
    # Resolve each explicit title independently, preferring the official short name.
    law_ids = set()
    if law_names:
        titles = dict(rows.order_by().values_list('document_id', 'document__title').distinct())
        if not titles:
            return []
        for name in law_names:
            if any(name != other and name in other for other in law_names):
                continue
            exact = {pk for pk, title in titles.items()
                     if re.sub(r'[（(]\d{4}.*?[）)]$', '', title).removeprefix('中华人民共和国') ==
                        name.removeprefix('中华人民共和国')}
            law_ids.update(exact or {pk for pk, title in titles.items() if name in title})
        if law_ids:
            rows = rows.filter(document_id__in=law_ids)
        elif requested_articles or '《' in query:
            return []
    elif not rows.exists():
        return []
    if requested_articles and law_names:
        # A document + article number is a deterministic lookup. Keep the same
        # revision, complete-clause and revocation checks without loading vectors.
        grouped = {}
        chunks = list(rows.select_related('document').defer('embedding').order_by('pk')[:MAX_CHUNKS + 1])
        for row in chunks[:MAX_CHUNKS]:
            grouped.setdefault((row.document_id, row.revision, row.locator), []).append(row)
        hits = []
        for (doc, revision, locator), group in grouped.items():
            document = group[0].document
            for article, text, ids in passages(group):
                if article_key(article) in requested_articles:
                    hits.append(Hit(doc, revision, locator, text, 1., document.source_date,
                                    title=document.title, article=article, chunk_ids=tuple(ids), excerpt_hash=digest(text)))
        hits = hits[:limit]
        update_current(candidate_count=sum(map(len, grouped.values())), truncated=len(chunks) > MAX_CHUNKS,
                       references=[{'document_id': h.document_id, 'revision': h.revision, 'locator': h.locator,
                                    'article': h.article, 'chunk_ids': list(h.chunk_ids), 'excerpt_hash': h.excerpt_hash} for h in hits])
        return hits
    vector = _query_vector(parts)
    focus = [term for term in focus_terms() if term in query]
    withdrawal = any(term in query for term in ('退场', '退出', '交接', '移交'))
    if withdrawal:
        focus = list(focus_terms())
    # Match the revenue and the duty to disclose within a single article.
    disclosure = (kind == 'LAW' and not (requested_articles or law_names or exact_subject or withdrawal)
                  and re.search(r'公共收益|共有收益|公共收入|共有部分.{0,10}收益', query)
                  and re.search(r'公开|公示|查阅|知情权', query))
    if disclosure:
        focus = ('共有部分的经营与收益', '共有部分经营', '公共收益', '共有收益', '共有部分产生的收入')
    minimum_cosine, minimum_coverage = retrieval_thresholds()
    update_current(minimum_cosine=minimum_cosine, minimum_coverage=minimum_coverage)
    fingerprint = providers.fingerprint()
    terms = relevance.terms(query)
    groups = relevance.concepts(query) if kind in ('GENERAL', 'CASE') and not exact_subject else ()
    from .subjects import matches
    # A named search can reuse a complete, revision-checked warm matrix.
    # Never build the entire corpus for a narrow lookup or use a truncated one.
    if document_id is not None:
        corpus = None
    elif law_ids:
        cached = _CORPUS_CACHE.get(kind)
        corpus = (cached[1] if cached and not cached[1].truncated and rag_cache_enabled()
                  and cached[0] == (*_corpus_signature(kind), len(vector), fingerprint) else None)
    else:
        corpus = _corpus(kind, fingerprint, len(vector))
    scanned = 0

    def entries():
        nonlocal scanned
        if corpus is not None:
            indices = []
            for index, row in enumerate(corpus.rows):
                if law_ids and row.document_id not in law_ids:
                    continue
                source_date = row.document.source_date
                if start and (source_date is None or source_date < start):
                    continue
                if end and (source_date is None or source_date > end):
                    continue
                if exact_subject and not matches(exact_subject, row.text + '\n' + row.document.title):
                    continue
                indices.append(index)
            scanned = len(indices)
            update_current(candidate_count=scanned, truncated=corpus.truncated)
            # Avoid copying the entire embedding matrix on every unfiltered search.
            matrix = corpus.matrix if len(indices) == len(corpus.rows) else corpus.matrix[indices]
            scores = matrix @ np.asarray(vector, dtype=np.float64) if indices else []
            for index, score in zip(indices, scores):
                yield corpus.rows[index], float(score)
            return
        for row in rows.select_related("document").order_by('pk')[:MAX_CHUNKS + 1].iterator(chunk_size=100):
            if scanned == MAX_CHUNKS:
                update_current(truncated=True)
                break
            scanned += 1
            update_current(candidate_count=scanned)
            if row.model_fingerprint != fingerprint or row.dimension != len(vector):
                raise providers.ProviderError("INDEX_MODEL_MISMATCH")
            if len(row.embedding) != row.dimension * 4:
                raise providers.ProviderError("INDEX_DIMENSION_MISMATCH")
            stored = providers.normalize(list(struct.unpack("<" + "f" * row.dimension, bytes(row.embedding))))
            if len(stored) != len(vector):
                raise providers.ProviderError("INDEX_DIMENSION_MISMATCH")
            if exact_subject and not matches(exact_subject, row.text + '\n' + row.document.title):
                continue
            yield row, sum(a * b for a, b in zip(vector, stored))

    for row, score in entries():
        key = (row.document_id, row.revision, row.locator)
        coverage, title_coverage = relevance.coverage(terms, row.text, row.document.title)
        if groups:
            concept, title_match = relevance.concept_coverage(groups, row.text, row.document.title)
            # Preserve full literal matches. A standalone topic needs corroboration
            # in the question or title to rescue a below-threshold embedding.
            if len(groups) >= 2 or title_match or coverage:
                coverage = max(coverage, .65 * concept + .35 * coverage)
                title_coverage = max(title_coverage, title_match)
        if kind == 'LAW' and (focus or requested_articles):
            law_rows.setdefault(key, []).append((row, score))
        if (kind in ('GENERAL', 'CASE') and not exact_subject and len(terms) >= 3
                and not coverage and score < .8):
            continue
        if not terms or (score < minimum_cosine and (len(terms) < 2 or coverage < minimum_coverage)):
            continue
        cosine = score
        score = 0.65 * score + 0.30 * coverage + 0.05 * title_coverage
        if kind == 'CASE' and not exact_subject:
            score = min(1., score + _case_bonus(query, row.document.title, row.text))
        entry = (score, row.pk, Hit(row.document_id, row.revision, row.locator, row.text, score, row.document.source_date, cosine, coverage, row.document.title))
        if key not in best or entry[:2] > best[key][:2]:
            best[key] = entry
    if law_rows:
        article_hits = []
        headed = set()
        for key, entries in law_rows.items():
            for article, text, ids in passages([row for row, _ in entries]):
                headed.add(key)
                focus_count = sum(term in text for term in focus)
                if requested_articles and article_key(article) not in requested_articles:
                    continue
                if not requested_articles and not focus_count:
                    continue
                if not requested_articles and withdrawal and not any(term in text for term in ('退场', '退出', '交接', '移交')):
                    continue
                if disclosure and not re.search(r'公开|公布|公示|查阅|查询', text):
                    continue
                row = entries[0][0]
                cosine = max(score for chunk, score in entries if chunk.pk in ids)
                coverage, _ = relevance.coverage(terms, text, row.document.title)
                score = .7 * cosine + .3 * coverage
                if withdrawal and not requested_articles:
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
        hits = selected[:limit] if requested_articles or (disclosure and selected) else (
            selected + [entry[2] for entry in sorted(best.values(), reverse=True)])[:limit]
    else:
        hits = (_hybrid_order(best.values(), limit) if kind in ('GENERAL', 'CASE') and not exact_subject
                else [entry[2] for entry in sorted(best.values(), reverse=True)])
        if hits and kind in ('GENERAL', 'CASE') and not exact_subject and hits[0].coverage >= minimum_coverage:
            # Keep semantic paraphrases with high cosine, but do not fill all five
            # slots with weak matches once we have a well-grounded leading hit.
            floor = hits[0].coverage * .6
            hits = [h for h in hits if h.coverage >= floor or h.cosine >= .85]
        hits = hits[:limit]
    update_current(references=[{'document_id': hit.document_id, 'revision': hit.revision, 'locator': hit.locator,
        **({'article': hit.article, 'chunk_ids': list(hit.chunk_ids), 'excerpt_hash': hit.excerpt_hash} if hit.article else {})} for hit in hits])
    return hits
