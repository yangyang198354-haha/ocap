"""MOD-404: leased tasks and atomic revision publication."""
import json
import struct
from datetime import timedelta

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from . import providers
from .conf import MAX_CHUNKS
from .models import CyberCapacity, CyberChunk, CyberDocument, CyberJob, CyberQuestion
from .parsers import extract


def ingest(document_id, revision):
    document = CyberDocument.objects.filter(pk=document_id, revision=revision, state="QUEUED").first()
    if document is None:
        return
    pages = extract(document.private_path)
    pieces = [(locator, text[start:start + 800]) for locator, text in pages for start in range(0, len(text), 700)]
    if len(pieces) + CyberChunk.objects.exclude(document_id=document_id).count() > MAX_CHUNKS:
        raise ValueError("INDEX_CAPACITY")
    rows = []
    for start in range(0, len(pieces), 16):
        batch = pieces[start:start + 16]
        vectors = providers.embed([text for _, text in batch])
        for offset, ((locator, text), vector) in enumerate(zip(batch, vectors)):
            rows.append(CyberChunk(document_id=document_id, revision=revision, chunk_no=start + offset,
                                   text=text, locator=locator, embedding=struct.pack("<" + "f" * len(vector), *vector),
                                   dimension=len(vector), model_fingerprint=providers.fingerprint()))
    with transaction.atomic():
        capacity_lock()
        current = CyberDocument.objects.select_for_update().get(pk=document_id)
        if current.revision != revision or current.state != "QUEUED":
            return
        if CyberChunk.objects.exclude(document_id=document_id).count() + len(rows) > MAX_CHUNKS:
            raise ValueError("INDEX_CAPACITY")
        CyberChunk.objects.filter(document_id=document_id).delete()
        CyberChunk.objects.bulk_create(rows, batch_size=100)
        current.active = True
        current.state = "READY"
        current.error_code = "OCR_PARTIAL" if getattr(pages, "partial", False) else None
        current.save(update_fields=["active", "state", "error_code", "updated_at"])


def claim_job(kind=None):
    now = timezone.now()
    with transaction.atomic():
        capacity_lock()
        exhausted = list(CyberJob.objects.select_for_update().filter(state="RUNNING", lease_until__lte=now, attempts__gte=2).order_by("pk"))
        for job in exhausted:
            job.state, job.error_code = "FAILED", "LEASE_EXHAUSTED"
            job.save(update_fields=["state", "error_code"])
            if job.kind == "INGEST":
                CyberDocument.objects.filter(pk=job.object_id, revision=job.revision, state="QUEUED").update(state="FAILED", active=False, error_code="LEASE_EXHAUSTED")
            elif job.kind == "QUESTION":
                from .orchestrator import terminal
                terminal(job.object_id, 'LEASE_EXHAUSTED')
            elif job.kind == "RISK":
                from .models import CyberRisk
                question = CyberQuestion.objects.filter(pk=job.object_id).first()
                if question is not None:
                    risk, _ = CyberRisk.objects.get_or_create(question=question)
                    CyberRisk.objects.filter(pk=risk.pk, state="FAILED").update(reason="风险识别任务租约耗尽，未完成识别")
        CyberJob.objects.filter(state="RUNNING", lease_until__lte=now, attempts__lt=2).update(state="QUEUED")
        candidates = CyberJob.objects.filter(state='QUEUED', attempts__lt=2)
        if kind:
            candidates = candidates.filter(kind=kind)
        for row in candidates.order_by("pk")[:20]:
            family = [row.kind]
            if CyberJob.objects.filter(kind__in=family, state="RUNNING", lease_until__gt=now).exists():
                continue
            updated = CyberJob.objects.filter(pk=row.pk, state="QUEUED", attempts=row.attempts).update(
                state="RUNNING", attempts=F("attempts") + 1, lease_until=now + timedelta(seconds=320 if row.kind == "INGEST" else 100))
            if updated:
                row.refresh_from_db()
                return row
    return None


def capacity_lock():
    CyberCapacity.objects.get_or_create(pk=1)
    return CyberCapacity.objects.select_for_update().get(pk=1)


def execute_job(job_id):
    job = CyberJob.objects.get(pk=job_id, state="RUNNING")
    try:
        if job.kind == "INGEST":
            ingest(int(job.object_id), job.revision)
        elif job.kind == "QUESTION":
            from .orchestrator import answer
            answer(job.object_id, attempt=job.attempts)
            if CyberQuestion.objects.filter(pk=job.object_id, state='FAILED').exists():
                CyberJob.objects.filter(pk=job.pk, attempts=job.attempts).update(state='FAILED', error_code='ANSWER_FAILED', lease_until=None)
                return
        elif job.kind == "RISK":
            from .audit import analyse_risk
            from .models import CyberRisk
            question = CyberQuestion.objects.get(pk=job.object_id)
            sent = "".join(event.payload.get("text", "") for event in question.events.filter(type="delta", emitted_at__isnull=False).order_by("seq"))
            CyberRisk.objects.update_or_create(question=question, defaults=analyse_risk(question.question, sent))
        else:
            raise ValueError("UNKNOWN_JOB")
        CyberJob.objects.filter(pk=job.pk, state="RUNNING", attempts=job.attempts).update(state="COMPLETE", lease_until=None)
    except Exception:
        # Never put provider errors, document content or questions in process logs.
        changed = CyberJob.objects.filter(pk=job.pk, state="RUNNING", attempts=job.attempts).update(state="FAILED", error_code="TASK_FAILED", lease_until=None)
        if job.kind == "INGEST":
            CyberDocument.objects.filter(pk=job.object_id, revision=job.revision, state="QUEUED").update(state="FAILED", active=False, error_code="INGEST_FAILED")
        elif job.kind == "QUESTION" and changed:
            from .orchestrator import terminal
            terminal(job.object_id, 'PROVIDER_UNAVAILABLE')
