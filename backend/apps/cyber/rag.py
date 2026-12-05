"""MOD-403 / IFC-415: bounded cosine search over published revisions."""
import heapq
import json
import struct
from dataclasses import dataclass
from datetime import date

from django.db.models import F

from . import providers
from .models import CyberChunk


@dataclass(frozen=True)
class Hit:
    document_id: int
    revision: int
    locator: str
    text: str
    score: float
    source_date: date | None


def search(query: str, kind: str | None = None, limit: int = 5) -> list[Hit]:
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 2000 or not 1 <= limit <= 5 or kind not in (None, "GENERAL", "CASE", "LAW"):
        raise ValueError("SEARCH_INPUT_INVALID")
    parts = [query.strip()[start:start + 800] for start in range(0, len(query.strip()), 800)]
    vectors = providers.embed(parts)
    if len({len(v) for v in vectors}) != 1:
        raise providers.ProviderError("EMBEDDING_INVALID")
    vector = providers.normalize([sum(v[index] for v in vectors) / len(vectors) for index in range(len(vectors[0]))])
    rows = CyberChunk.objects.filter(document__active=True, document__state="READY", revision=F("document__revision"))
    if kind:
        rows = rows.filter(document__kind=kind)
    best = []
    for row in rows.select_related("document").iterator(chunk_size=100):
        if row.model_fingerprint != providers.fingerprint() or row.dimension != len(vector):
            raise providers.ProviderError("INDEX_MODEL_MISMATCH")
        if len(row.embedding) != row.dimension * 4:
            raise providers.ProviderError("INDEX_DIMENSION_MISMATCH")
        stored = providers.normalize(list(struct.unpack("<" + "f" * row.dimension, bytes(row.embedding))))
        if len(stored) != len(vector):
            raise providers.ProviderError("INDEX_DIMENSION_MISMATCH")
        score = sum(a * b for a, b in zip(vector, stored))
        entry = (score, row.pk, Hit(row.document_id, row.revision, row.locator, row.text, score, row.document.source_date))
        heapq.heappush(best, entry)
        if len(best) > limit:
            heapq.heappop(best)
    return [entry[2] for entry in sorted(best, reverse=True)]
