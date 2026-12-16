"""Durable handoff receipts. Live events have a sequence before a database PK."""
import logging
import time
import uuid
from datetime import datetime

from django.core import signing
from django.db import DatabaseError, connection, transaction
from django.db.models import Case, DateTimeField, F, Q, When
from django.utils import timezone

from .audit_buffer import spool_root, write_signed
from .models import CyberEvent, CyberQuestion

logger = logging.getLogger(__name__)
SALT = 'cyber.sse.intent.v1'
PROGRESS = ('process', 'thinking', 'draft')
PROTECTED = ('sources', 'delta', 'revision')


def _remove(paths):
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning('SSE_INTENT_CLEANUP_PENDING')


def _apply(question_id, records, *, legacy=False):
    # Concurrent consumers and recovery can reach the database out of order.
    # Always keep the earliest attempt, and never recreate a deleted event.
    cases, ids, paths = [], [], []
    field = 'pk__in' if legacy else 'seq__in'
    for path, keys, stamp in sorted(records, key=lambda record: record[2]):
        paths.append(path)
        ids.extend(keys)
        cases.append(When(Q(**{field: keys}) & (Q(emitted_at__isnull=True) | Q(emitted_at__gt=stamp)), then=stamp))
    CyberEvent.objects.filter(question_id=question_id, type__in=PROGRESS + PROTECTED, **{field: ids}).update(
        emitted_at=Case(*cases, default=F('emitted_at'), output_field=DateTimeField()))
    transaction.on_commit(lambda: _remove(paths))


class DeliveryIntents:
    def __init__(self, question_id):
        self.question_id = question_id
        self.pending = []
        self.has_live = False

    def record(self, batch, *, checked=False):
        allowed = PROGRESS + PROTECTED if checked else PROGRESS
        if any(event.type not in allowed or event.question_id != self.question_id for event in batch):
            raise ValueError('INVALID_PROGRESS_BATCH')
        keys = [event.seq for event in batch if event.emitted_at is None]
        if not keys:
            return True
        at = timezone.now()
        body = {'question': str(self.question_id), 'seq': keys, 'at': at.isoformat()}
        try:
            path = write_signed(uuid.uuid4().hex + '.sse', body, salt=SALT)
        except OSError:
            # The caller must commit to MySQL instead. Never yield an unrecorded frame.
            logger.warning('SSE_INTENT_SYNC_FALLBACK')
            return False
        self.pending.append((path, keys, at))
        self.has_live |= any(event.pk is None for event in batch)
        if len(self.pending) >= 16 and not checked:
            self.flush()
        return True

    def flush(self):
        if self.pending:
            if self.has_live:
                # Disconnect may precede the worker's next archive checkpoint.
                from .live_stream import archive_locked
                with transaction.atomic():
                    question = CyberQuestion.objects.select_for_update().filter(pk=self.question_id).first()
                    if question:
                        archive_locked(question)
                    _apply(self.question_id, self.pending)
            else:
                _apply(self.question_id, self.pending)
            self.pending = []
            self.has_live = False

    def close(self):
        try:
            self.flush()
        except DatabaseError:
            logger.warning('SSE_INTENT_RECOVERY_PENDING')


def use_journal():
    return connection.vendor == 'mysql'


def recover_deliveries(limit=32):
    """Worker startup/maintenance replays abandoned receipts, never SSE payloads."""
    cutoff = time.time() - 90
    processed = 0
    for path in spool_root().glob('*.sse'):
        if processed >= limit:
            break
        try:
            if path.is_symlink() or path.stat().st_mtime > cutoff:
                continue
            processed += 1
            body = signing.loads(path.read_text(encoding='utf-8'), salt=SALT)
            at = datetime.fromisoformat(body['at'])
            legacy = 'seq' not in body
            keys = body['ids'] if legacy else body['seq']
            if not timezone.is_aware(at) or not 1 <= len(keys) <= 30:
                raise ValueError('INVALID_INTENT')
            qid = uuid.UUID(body['question'])
            if not legacy and CyberQuestion.objects.filter(pk=qid).exists() and (
                    CyberEvent.objects.filter(question_id=qid, seq__in=keys).count() != len(keys)):
                # The frame recovery sweep may not have reached this question yet.
                continue
            _apply(qid, [(path, keys, at)], legacy=legacy)
        except FileNotFoundError:
            continue
        except (DatabaseError, OSError):
            logger.warning('SSE_INTENT_RECOVERY_PENDING')
            break
        except (signing.BadSignature, KeyError, TypeError, ValueError):
            logger.error('SSE_INTENT_INVALID')
