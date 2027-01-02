"""MOD-404: leased tasks and atomic revision publication."""
import json
import struct
from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from . import providers
from .conf import MAX_CHUNKS
from .models import CyberCapacity, CyberChunk, CyberDocument, CyberJob, CyberQuestion
from .parsers import extract


def ingest(document_id, revision, *, job=None):
    document = CyberDocument.objects.filter(pk=document_id, revision=revision, state="QUEUED").first()
    if document is None:
        return
    from .kb_slicing import pieces as segment, sections
    source = document.sources.filter(revision=revision).first()
    pages = source.pages if source else extract(document.private_path)
    if document.slicing:
        parts = segment(sections(pages), document.slicing)
        if not parts:
            raise ValueError("DOCUMENT_EMPTY_OR_LIMIT")
        pieces = [(part['locator'], part['text']) for part in parts]
    else:
        pieces = [(locator, text[start:start + 800]) for locator, text in pages for start in range(0, len(text), 700)]
    if len(pieces) + CyberChunk.objects.exclude(document_id=document_id).count() > MAX_CHUNKS:
        raise ValueError("INDEX_CAPACITY")
    rows = []
    for start in range(0, len(pieces), 16):
        if job is not None and not CyberJob.objects.filter(
                pk=job.pk, state='RUNNING', attempts=job.attempts, lease_until__gt=timezone.now()).exists():
            return
        batch = pieces[start:start + 16]
        vectors = providers.embed([text for _, text in batch])
        for offset, ((locator, text), vector) in enumerate(zip(batch, vectors)):
            rows.append(CyberChunk(document_id=document_id, revision=revision, chunk_no=start + offset,
                                   text=text, locator=locator, embedding=struct.pack("<" + "f" * len(vector), *vector),
                                   dimension=len(vector), model_fingerprint=providers.fingerprint()))
    with transaction.atomic():
        capacity_lock()
        if job is not None and not CyberJob.objects.select_for_update().filter(pk=job.pk,state='RUNNING',attempts=job.attempts,lease_until__gt=timezone.now()).exists():
            return
        current = CyberDocument.objects.select_for_update().get(pk=document_id)
        if current.revision != revision or current.state != "QUEUED":
            return
        if CyberChunk.objects.exclude(document_id=document_id).count() + len(rows) > MAX_CHUNKS:
            raise ValueError("INDEX_CAPACITY")
        if not source:
            current.sources.create(revision=revision, pages=list(pages))
        current.sources.exclude(revision=revision).exclude(
            revision__in=current.originals.values('revision')).delete()
        CyberChunk.objects.filter(document_id=document_id).delete()
        CyberChunk.objects.bulk_create(rows, batch_size=100)
        current.active = not current.paused
        current.state = "READY"
        current.error_code = "OCR_PARTIAL" if getattr(pages, "partial", False) or (source and current.error_code == "OCR_PARTIAL") else None
        current.save(update_fields=["active", "state", "error_code", "updated_at"])


QUESTION_LEASE_SECONDS = 90
LEASE_RENEW_INTERVAL = 15


def renew_question_lease(job, *, now=None):
    now = now or timezone.now()
    return bool(CyberJob.objects.filter(
        pk=job.pk, kind='QUESTION', state='RUNNING', attempts=job.attempts,
        lease_until__gt=now,
    ).update(lease_until=now + timedelta(seconds=QUESTION_LEASE_SECONDS)))


def finish_question_job(job, code=None):
    # Use the same Question -> Job lock order as publication.
    from .orchestrator import terminal
    from .observability import safe_code
    with transaction.atomic():
        question = CyberQuestion.objects.select_for_update().filter(pk=job.object_id).first()
        current = CyberJob.objects.select_for_update().filter(
            pk=job.pk, state='RUNNING', attempts=job.attempts,
            lease_until__gt=timezone.now()).first()
        if current is None:
            return
        if question is None:
            state, error = 'FAILED', 'TASK_FAILED'
        else:
            if question.state in ('QUEUED', 'RUNNING'):
                terminal(question.pk, code or 'TASK_FAILED', attempt=job.attempts)
                question.refresh_from_db()
            payload = question.events.filter(type='error').order_by('-seq').values_list('payload', flat=True).first() or {}
            state = 'COMPLETE' if question.state == 'COMPLETE' else 'CANCELLED' if question.state == 'CANCELLED' else 'FAILED'
            error = None if state == 'COMPLETE' else safe_code(payload.get('code', code or 'TASK_FAILED'))
        current.state, current.error_code, current.lease_until = state, error, None
        current.save(update_fields=['state', 'error_code', 'lease_until'])


def claim_job(kind=None, *, reserve_tool=False):
    rows = _claim_jobs(kind, reserve_tool=reserve_tool)
    return rows[0] if rows else None


def claim_questions(slots, *, limit, reserve_tool=False):
    """Lease up to two independent conversations in a single transaction."""
    if limit not in (1, 2) or not 1 <= slots <= limit:
        raise ValueError('invalid question capacity')
    return _claim_jobs('QUESTION', reserve_tool=reserve_tool, limit=limit, slots=slots)


def _claim_jobs(kind, *, reserve_tool, limit=1, slots=1):
    now = timezone.now()
    # Polling an idle queue must not serialize with question admission. This is
    # only a hint; all claims and lease recovery are rechecked under the lock.
    waiting = Q(state='QUEUED', attempts__lt=2)
    if kind:
        waiting &= Q(kind=kind)
    if not CyberJob.objects.filter(waiting | Q(state='RUNNING', lease_until__lte=now)).exists():
        return []
    claimed = []
    claim_started = timezone.now()
    with transaction.atomic():
        capacity_lock()
        now = timezone.now()
        # A locking range scan of the lease index can deadlock with publication
        # (which updates the primary key first). Discover expired IDs without
        # locks, then recheck by primary key after locking the question.
        expired = list(CyberJob.objects.filter(state='RUNNING', lease_until__lte=now)
                       .order_by('pk').values_list('pk', 'kind', 'object_id', 'attempts'))
        for pk, expired_kind, object_id, attempts in expired:
            if expired_kind == 'QUESTION':
                CyberQuestion.all_objects.select_for_update().filter(pk=object_id).only('pk').first()
            job = CyberJob.objects.select_for_update().filter(pk=pk, state='RUNNING',
                attempts=attempts, lease_until__lte=now).first()
            if job is None:
                continue
            if job.attempts < 2:
                job.state = 'QUEUED'
                job.save(update_fields=['state'])
                continue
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
        candidates = CyberJob.objects.filter(state='QUEUED', attempts__lt=2)
        if kind:
            candidates = candidates.filter(kind=kind)
        running = CyberJob.objects.filter(state='RUNNING', lease_until__gt=now)
        busy_sessions = set()
        if kind == 'QUESTION':
            active_ids = list(running.filter(kind=kind).values_list('object_id', flat=True)[:limit])
            slots = min(slots, limit - len(active_ids))
            if slots <= 0:
                return []
            if active_ids:
                busy_sessions.update(CyberQuestion.all_objects.filter(pk__in=active_ids,
                    session_id__isnull=False).values_list('session_id', flat=True))
        for row in candidates.order_by("pk")[:20]:
            if kind != 'QUESTION' and running.filter(kind=row.kind).exists():
                continue
            # Take locks in the same Question -> Job order as cancellation.
            # A fresh lease and its RUNNING transition share one commit.
            question = None
            if row.kind == 'QUESTION':
                question = CyberQuestion.objects.select_for_update().only('state', 'budget', 'session_id').filter(
                    pk=row.object_id).first()
                if question and question.session_id:
                    if question.session_id in busy_sessions:
                        continue
                    busy_sessions.add(question.session_id)
            updated = CyberJob.objects.filter(pk=row.pk, state="QUEUED", attempts=row.attempts).update(
                state="RUNNING", attempts=F("attempts") + 1, lease_until=now + timedelta(seconds=QUESTION_LEASE_SECONDS if row.kind == "QUESTION" else 320 if row.kind == "INGEST" else 300))
            if updated:
                if question is not None and not row.attempts and question.state == 'QUEUED':
                    question.state = 'RUNNING'
                    fields = ['state']
                    # The reservation belongs to this in-memory lease only.
                    # A lost process cannot spend it again on a later attempt.
                    if (reserve_tool and question.budget.get('tools')
                            and 'tool_remaining' not in question.budget):
                        from .execution import debit_budget
                        debit_budget(question, 'tool_remaining')
                        fields.append('budget')
                        row._reserved_tool = True
                    question.save(update_fields=fields)
                row.refresh_from_db()
                claimed.append(row)
                if len(claimed) == slots:
                    break
        before_commit = timezone.now()
    committed = timezone.now()
    for row in claimed:
        row._claim_times = (claim_started, before_commit, committed, len(claimed))
    return claimed


def capacity_lock():
    return CyberCapacity.objects.select_for_update().get_or_create(pk=1)[0]


def execute_job(job_id, *, claimed=None):
    job = CyberJob.objects.filter(pk=job_id, state="RUNNING", lease_until__gt=timezone.now()).first()
    if job is None:
        return
    if claimed is not None and (claimed.pk != job.pk or claimed.attempts != job.attempts):
        return
    def active():
        return CyberJob.objects.filter(pk=job.pk, state='RUNNING', attempts=job.attempts, lease_until__gt=timezone.now())
    try:
        if job.kind == "INGEST":
            ingest(int(job.object_id), job.revision, job=job)
        elif job.kind == "QUESTION":
            from .orchestrator import answer
            if claimed is not None:
                retired = answer(job.object_id, attempt=job.attempts, job_id=job.pk,
                                 prepaid_tool=claimed.__dict__.pop('_reserved_tool', False))
                if retired:
                    return True
            else:
                answer(job.object_id, attempt=job.attempts)
            if CyberQuestion.objects.filter(pk=job.object_id, state='FAILED').exists():
                from .observability import safe_code
                code=CyberQuestion.objects.get(pk=job.object_id).events.filter(type='error').order_by('-seq').values_list('payload',flat=True).first() or {}
                active().update(state='FAILED', error_code=safe_code(code.get('code')), lease_until=None)
                return
        elif job.kind == "RISK":
            from .audit import analyse_risk
            from .models import CyberRisk
            question = CyberQuestion.objects.get(pk=job.object_id)
            sent = "".join(event.payload.get("text", "") for event in question.events.filter(type="delta", emitted_at__isnull=False).order_by("seq"))
            result=analyse_risk(question.question, sent)
            with transaction.atomic():
                if active().select_for_update().first() is None:
                    return
                CyberRisk.objects.update_or_create(question=question, defaults=result)
        else:
            raise ValueError("UNKNOWN_JOB")
        active().update(state="COMPLETE", lease_until=None)
    except Exception:
        # Never put provider errors, document content or questions in process logs.
        with transaction.atomic():
            # Match admission/publish ordering: Question before Job for QUESTION work.
            if job.kind == 'QUESTION' and CyberQuestion.objects.select_for_update().filter(pk=job.object_id).first() is None:
                return
            if active().select_for_update().first() is None:
                return
            if job.kind == 'QUESTION':
                finish_question_job(job, 'TASK_FAILED')
                return
            changed=active().update(state='FAILED',error_code='TASK_FAILED',lease_until=None)
            if job.kind == 'INGEST' and changed:
                CyberDocument.objects.filter(pk=job.object_id, revision=job.revision, state='QUEUED').update(state='FAILED',active=False,error_code='INGEST_FAILED')
