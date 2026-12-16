"""Private Redis Streams for masked SSE text. MySQL remains the replay archive.

The Question row lock serializes all seq allocators. A live frame is recoverable
from a private encrypted file before XADD. The next normal writer imports these
frames in its own transaction before it allocates another sequence number.
"""
import base64
import json
import logging
import os
import time
import uuid
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core import signing
from django.db import connection, transaction
from django.utils.crypto import salted_hmac

from .audit_buffer import spool_root, write_signed
from .models import CyberEvent, CyberQuestion

logger = logging.getLogger(__name__)
SOCKET = '/run/ocap-cyber-streams/redis.sock'
SALT = 'cyber.sse.live.v1'
LIVE = ('draft', 'thinking')
TTL = 300
WAKE_STREAM = 'ocap:cyber:question-ready'


def enabled():
    if connection.vendor != 'mysql' or os.environ.get('CYBER_STREAMS', '1') == '0':
        return False
    try:
        return Path(SOCKET).is_socket()
    except OSError:
        return False


@lru_cache(maxsize=1)
def _client():
    import redis
    return redis.Redis(unix_socket_path=SOCKET, socket_timeout=.4, socket_connect_timeout=.08,
                       retry_on_timeout=False, decode_responses=True)


def _key(qid):
    return 'ocap:cyber:' + str(qid)


def _marker(qid):
    return salted_hmac('cyber.question-ready', str(qid), algorithm='sha256').hexdigest()[:32]


def notify_question_ready(qid, before_commit):
    """Run after admission commits. The stream is a hint, never a job queue."""
    if not enabled():
        return
    try:
        # Keep the wake stream anonymous. The short-lived timestamp is only
        # diagnostic, never used to decide whether a job can be claimed.
        marker = _marker(qid)
        stamp = json.dumps([before_commit, time.time()])
        pipe = _client().pipeline(transaction=False)
        pipe.set(WAKE_STREAM + ':' + marker, stamp, ex=TTL)
        pipe.xadd(WAKE_STREAM, {'ready': marker}, maxlen=1, approximate=False)
        pipe.execute()
    except Exception:
        logger.warning('CYBER_WAKE_WRITE_FALLBACK')


def wait_question_ready(cursor, timeout):
    """Read from the previous cursor so a notification during a scan isn't lost."""
    try:
        data = _client().xread({WAKE_STREAM: cursor}, count=1, block=max(1, int(timeout * 1000)))
        if not data:
            return cursor, None
        key, fields = data[0][1][0]
        return key, (fields['ready'], time.time())
    except Exception:
        # Avoid a tight reconnect loop and keep polling even after a Redis restart.
        time.sleep(timeout)
        return '0-0', None


def queue_timings(execution, created_at, started_at):
    """Collect after publication. Missing or coalesced notifications stay unmeasured."""
    if not getattr(execution, 'claim_times', None):
        return {}
    start, before, end, size = execution.claim_times
    result = {
        'claim_work': ((before - start).total_seconds(), 1),
        'claim_commit': ((end - before).total_seconds(), size),
        'claim_dispatch': ((started_at - end).total_seconds(), 1),
    }
    if not enabled():
        return result
    try:
        marker = _marker(execution.question_id)
        raw = _client().get(WAKE_STREAM + ':' + marker)
        if raw:
            before_admit, admitted = json.loads(raw)
            if created_at.timestamp() <= before_admit <= admitted <= started_at.timestamp():
                result['admit_commit'] = (admitted - before_admit, 1)
                if admitted <= start.timestamp():
                    result['claim_wait'] = (start.timestamp() - admitted, 1)
                wake = execution.last_wake
                if wake and wake[0] == marker and admitted <= wake[1] <= start.timestamp():
                    result['wake_delay'] = (wake[1] - admitted, 1)
    except Exception:
        logger.debug('CYBER_WAKE_METRICS_UNAVAILABLE')
    return result


def _cipher():
    key = salted_hmac(SALT, 'masked-frame', secret=settings.SECRET_KEY, algorithm='sha256').digest()
    return Fernet(base64.urlsafe_b64encode(key))


def _decode(qid, seq, token):
    row = json.loads(_cipher().decrypt(token.encode()))
    if (row['question'] != str(qid) or row['seq'] != seq or row['type'] not in LIVE
            or not isinstance(row['payload'].get('text'), str)):
        raise ValueError('INVALID_LIVE_EVENT')
    return CyberEvent(question_id=qid, seq=seq, type=row['type'], payload=row['payload'])


def _send(qid, seq, token):
    try:
        # Stream IDs follow SSE cursors, including after reconnect. A notification
        # can arrive late after another commit. SQL always fills any such gap.
        with _client().pipeline() as pipe:
            pipe.xadd(_key(qid), {'frame': token}, id=f'{seq}-0', maxlen=256, approximate=False)
            pipe.expire(_key(qid), TTL)
            pipe.execute()
        return True
    except Exception:
        logger.warning('CYBER_STREAM_WRITE_FALLBACK')
        return False


def notify(event):
    """No protected text or citations in Redis. Wake readers after SQL commit."""
    if enabled():
        transaction.on_commit(lambda: _send(event.question_id, event.seq, ''))


def read(qid, after):
    """Wait for a live frame or an archive wakeup, bounded for outage/heartbeat."""
    try:
        response = _client().xread({_key(qid): f'{after}-0'}, count=1, block=100)
        if response:
            stream_id, fields = response[0][1][0]
            if stream_id == f'{after + 1}-0' and fields['frame']:
                return _decode(qid, after + 1, fields['frame'])
    except Exception:
        logger.warning('CYBER_STREAM_READ_FALLBACK')
        time.sleep(.08)
    return None


def _pending(qid):
    # Call only with the question locked. A rolled-back transaction leaves the
    # file in place. A committed one can be replayed safely after a crash.
    return sorted(spool_root().glob(f'{qid.hex}-*.live'))


def _cleanup(paths):
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning('CYBER_STREAM_CLEANUP_PENDING')


def archive_locked(question):
    if connection.vendor != 'mysql' and not enabled():
        return
    paths = _pending(question.pk)
    if not paths:
        return
    last = question.events.order_by('-seq').values_list('seq', flat=True).first() or 0
    events = []
    for path in paths:
        seq = int(path.stem.split('-')[-1])
        if seq <= last:
            continue
        if seq != last + 1 or path.is_symlink():
            raise ValueError('INVALID_LIVE_SEQUENCE')
        token = signing.loads(path.read_text(encoding='utf-8'), salt=SALT)
        events.append(_decode(question.pk, seq, token))
        last = seq
    if events:
        CyberEvent.objects.bulk_create(events)
    transaction.on_commit(lambda: _cleanup(paths))


def stage_locked(question, kind, payload):
    """Return True if handled. A failed XADD immediately reuses the SQL path."""
    if kind not in LIVE or not enabled():
        return False
    last = question.events.order_by('-seq').values_list('seq', flat=True).first() or 0
    paths = _pending(question.pk)
    if paths:
        last = max(last, int(paths[-1].stem.split('-')[-1]))
    seq = last + 1
    frame = {'question': str(question.pk), 'seq': seq, 'type': kind, 'payload': payload}
    token = _cipher().encrypt(json.dumps(frame, ensure_ascii=False).encode()).decode()
    try:
        write_signed(f'{question.pk.hex}-{seq:010d}.live', token, salt=SALT)
    except OSError:
        logger.warning('CYBER_STREAM_SPOOL_FALLBACK')
        return False
    if not _send(question.pk, seq, token):
        archive_locked(question)
    return True


def recover_frames(limit=32):
    cutoff = time.time() - 90
    seen = set()
    for path in spool_root().glob('*.live'):
        if len(seen) >= limit:
            break
        try:
            if path.is_symlink() or path.stat().st_mtime > cutoff:
                continue
            qid = uuid.UUID(path.stem.split('-')[0])
            if qid in seen:
                continue
            seen.add(qid)
            with transaction.atomic():
                question = CyberQuestion.objects.select_for_update().filter(pk=qid).first()
                if question is None:
                    _cleanup(_pending(qid))
                else:
                    archive_locked(question)
        except FileNotFoundError:
            continue
        except (OSError, signing.BadSignature, InvalidToken, KeyError, ValueError):
            logger.error('CYBER_STREAM_RECOVERY_FAILED')
