"""Execution-scoped batches, commit acknowledgements and signed durable retries."""
import copy
import base64
import hashlib
import json
import logging
import os
import time
import uuid
import zlib
from concurrent.futures import TimeoutError as FuturesTimeout
from pathlib import Path
from threading import RLock
from contextlib import contextmanager

from django.conf import settings
from django.core import signing
from django.db import DatabaseError, transaction
from django.utils import timezone

from .models import CyberAuditCheckpoint, CyberQuestion, CyberTrace

TRACE_FIELDS = ('stage', 'expert', 'tool', 'hit_count', 'elapsed_ms', 'model', 'prompt_version', 'error_code', 'metrics', 'details')
SALT = 'cyber.audit.batch.v1'
logger = logging.getLogger(__name__)


def _in_transaction():
    """当前连接是否已在事务里（通常是持 Question 行锁的事务）。"""
    try:
        from django.db import connection
        return connection.in_atomic_block
    except Exception:
        return False


def spool_root():
    root = Path(os.environ.get('CYBER_PRIVATE_ROOT', str(settings.BASE_DIR/'var'/'cyber-private')))/'audit-retry'
    if root.is_symlink() or root.parent.is_symlink(): raise OSError('AUDIT_SPOOL_UNSAFE')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    return root


def journal(body):
    name = f"{uuid.UUID(body['question']).hex}-{body['attempt']:03}-{body['ordinal']:04}-{body['id']}.batch"
    return write_signed(name, body, salt=SALT)


def write_signed(name, body, *, salt):
    root = spool_root()
    target = root/name
    if target.is_symlink(): raise OSError('AUDIT_SPOOL_UNSAFE')
    if not target.exists():
        # 独立随机文件名，避免叠加完整批次名后超出 Windows 路径限制。
        temp = root/(uuid.uuid4().hex+'.tmp')
        try:
            with temp.open('x', encoding='utf-8') as stream:
                os.chmod(temp, 0o600)
                stream.write(signing.dumps(body, salt=salt, compress=True))
                stream.flush(); os.fsync(stream.fileno())
            os.replace(temp, target)
            if os.name != 'nt':
                descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
                try: os.fsync(descriptor)
                finally: os.close(descriptor)
        finally:
            temp.unlink(missing_ok=True)
    return target


def digest(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def pack_checkpoint(snapshot, diagnostics):
    raw=json.dumps({'snapshot':snapshot,'diagnostics':diagnostics},ensure_ascii=False,separators=(',',':')).encode()
    return {'format':'zlib-json-v1','data':base64.b64encode(zlib.compress(raw)).decode('ascii')}


def checkpoint_data(checkpoint):
    """Lossless, bounded decoding; accepts pre-compression checkpoints too."""
    snapshot,diagnostics=checkpoint.snapshot,checkpoint.diagnostics
    if snapshot.get('format')=='zlib-json-v1':
        try:
            decoder=zlib.decompressobj()
            raw=decoder.decompress(base64.b64decode(snapshot['data'],validate=True),4*1024*1024+1)
            if len(raw)>4*1024*1024 or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail: raise ValueError()
            data=json.loads(raw)
            if set(data)!={'snapshot','diagnostics'}: raise ValueError()
            snapshot,diagnostics=data['snapshot'],data['diagnostics']
        except Exception:
            raise ValueError('AUDIT_CHECKPOINT_INVALID') from None
    from .performance import validate_snapshot
    if not validate_snapshot(snapshot) or not isinstance(diagnostics,list) or len(diagnostics)>512:
        raise ValueError('AUDIT_CHECKPOINT_INVALID')
    return snapshot,diagnostics


def apply_batch(body):
    """Question lock serializes receipt lookup, sequence allocation and all writes."""
    from .observability import _emit_process_batch_locked, diagnostic_details
    from .performance import validate_snapshot
    if (set(body) != {'id','question','attempt','ordinal','events','traces','snapshot','final','materialize'}
            or not 1 <= body['attempt'] <= 100 or not 1 <= body['ordinal'] <= 1024
            or len(body['events']) > 128 or len(body['traces']) > 512
            or not validate_snapshot(body['snapshot'])):
        raise ValueError('AUDIT_BATCH_INVALID')
    uuid.UUID(body['id']); uuid.UUID(body['question'])
    rows=[]
    for data in body['traces']:
        if set(data)!=set(TRACE_FIELDS) or (data['details'] and diagnostic_details(data['details'])!=data['details']):
            raise ValueError('AUDIT_BATCH_INVALID')
        row=CyberTrace(**data, question_id=body['question'])
        row.full_clean(exclude=['question']+[key for key in TRACE_FIELDS if data[key] in ('',None,[],{})])
        rows.append(row)
    checksum=digest(body)
    with transaction.atomic():
        questions=CyberQuestion.objects
        if body['events'] or body['materialize']:
            questions=questions.select_for_update().select_related('user')
        question=questions.filter(pk=body['question']).first()
        if question is None: return  # Expired/deleted questions must never be resurrected.
        checkpoint,_=CyberAuditCheckpoint.objects.select_for_update().get_or_create(question=question,attempt=body['attempt'])
        previous=checkpoint.batches.get(body['id'])
        if previous:
            if previous!=checksum: raise ValueError('AUDIT_BATCH_CONFLICT')
            return
        if checkpoint.state=='FINAL': raise ValueError('AUDIT_BATCH_AFTER_FINAL')
        if len(checkpoint.batches)>=1024: raise ValueError('AUDIT_BATCH_LIMIT')
        if checkpoint.trace_count and (checkpoint.trace_count>len(rows) or
                digest(body['traces'][:checkpoint.trace_count])!=checkpoint.trace_digest):
            raise ValueError('AUDIT_BATCH_PREFIX_INVALID')
        _emit_process_batch_locked(question,body['events'],attempt=body['attempt'])
        if body['materialize']:
            if checkpoint.trace_count>len(rows): raise ValueError('AUDIT_BATCH_PREFIX_INVALID')
            CyberTrace.objects.bulk_create(rows[checkpoint.trace_count:], batch_size=100)
            checkpoint.trace_count=len(rows)
            checkpoint.trace_digest=digest(body['traces'])
        checkpoint.batches={**checkpoint.batches,body['id']:checksum}
        if body['ordinal']>=checkpoint.ordinal:
            checkpoint.ordinal=body['ordinal']
            checkpoint.snapshot={} if body['final'] else pack_checkpoint(body['snapshot'],body['traces'])
            checkpoint.diagnostics=[]
        checkpoint.state='FINAL' if body['final'] else 'RUNNING'
        checkpoint.save(update_fields=['batches','snapshot','diagnostics','trace_count','trace_digest','ordinal','state','updated_at'])


def write_batch(body, acknowledged):
    path=journal(body)  # Durable before DB write; also survives an outer transaction rollback.
    for attempt in range(3):
        try:
            apply_batch(body)
            def committed():
                acknowledged()
                try: path.unlink(missing_ok=True)
                except OSError: logger.warning('AUDIT_RETRY_CLEANUP_PENDING')
            transaction.on_commit(committed)
            return
        except DatabaseError:
            if attempt==2: raise
            from django.db import connection,close_old_connections
            if not connection.in_atomic_block: close_old_connections()
            time.sleep(.025*(attempt+1))


class ExecutionBuffer:
    # 事务内等待后台批次的上限：后台写要 select_for_update 同一 Question 行，
    # 恰好与本连接持有的行锁互锁（每次建连等满 innodb_lock_wait_timeout 再重试）。
    DRAIN_TIMEOUT = 5.0

    def __init__(self, question_id, attempt, audit):
        self.question_id=question_id
        self.attempt=attempt or 1
        self.audit=audit
        self.lock=RLock()
        self.traces=[]
        self.events=[]
        self.inflight={}
        self.ordinal=0
        self.frozen_trace_count=0
        self.writer=None
        self.pending=[]
        self.pending_ids=set()

    @contextmanager
    def atomic(self):
        # Always acquire buffer before Question: parallel graph tasks use this order.
        # 先等后台批次落地再取行锁，否则后台线程的 select_for_update 会等到锁超时（50s×3 次重试）。
        self.drain(timeout=None if not _in_transaction() else self.DRAIN_TIMEOUT)
        with self.lock, transaction.atomic():
            yield

    def append(self, row):
        with self.lock: self.traces.append(row)

    def process(self, event, detail=None):
        from .observability import _validate, _diagnostic_parts
        event=_validate(event)
        base,extras=_diagnostic_parts(detail or event)
        with self.lock:
            self.events.append({'event':copy.deepcopy(event),'detail':copy.deepcopy(detail or event),
                                'occurred_at':timezone.now().isoformat()})
            self.traces.append(CyberTrace(question_id=self.question_id,stage=base.get('stage') or 'route',
                expert=base.get('expert'),tool=base['kind'],error_code=base.get('code'),
                elapsed_ms=base.get('elapsed_ms',0),hit_count=base.get('hit_count',0),
                details={'version':1,'attempt':self.attempt,**base,**extras}))
            if len(self.events)>=16: self.flush()

    def _background_allowed(self):
        """SQLite 单写者且内存库不可跨线程，只有真实数据库连接才异步落库。"""
        try:
            from django.db import connection
            return connection.vendor != 'sqlite'
        except Exception:
            return False

    def drain(self, timeout=None):
        """等待后台批次；超时的批次留在队列里等下一次（不会丢弃，也不会重写）。"""
        if _in_transaction():
            # 本连接已持 Question 行锁，后台批次的 select_for_update 不可能先完成，
            # 等待只会叠加锁超时；事务内产生的批次已改为同步写。
            return False
        pending, self.pending = self.pending, []
        stalled = []
        for future in pending:
            try:
                future.result(timeout=timeout)
            except FuturesTimeout:
                stalled.append(future)
            except Exception:
                logger.warning('AUDIT_BATCH_RETRY_PENDING')
        if stalled:
            self.pending = stalled + self.pending
            logger.warning('AUDIT_BATCH_DRAIN_TIMEOUT')
        return not stalled

    def _write(self, body, *, blocking):
        # 事务内提交后台批次会与自己的行锁互等（每次 50s 锁超时再重试），必须同步写。
        if blocking or _in_transaction() or not self._background_allowed():
            write_batch(body,lambda key=body['id']:self._ack(key))
            return
        if self.writer is None:
            from concurrent.futures import ThreadPoolExecutor
            self.writer=ThreadPoolExecutor(max_workers=1,thread_name_prefix='cyber-audit')
        self.pending_ids.add(body['id'])
        self.pending.append(self.writer.submit(self._write_background, body))

    def _write_background(self, body):
        from django.db import close_old_connections
        close_old_connections()
        try:
            write_batch(body,lambda key=body['id']:self._ack(key))
        except Exception:
            logger.warning('AUDIT_BATCH_RETRY_PENDING')
        finally:
            self.pending_ids.discard(body['id'])
            close_old_connections()

    def close(self):
        """执行结束：把队列里剩余的批次写完再释放线程。"""
        self.drain()
        with self.lock:
            if self.writer is not None:
                self.writer.shutdown(wait=False)
                self.writer=None

    def flush(self, *, checkpoint=False, final=False, materialize=False):
        blocking = final or materialize or checkpoint
        # 后台批次的 ack 需要同一把锁，等待必须发生在锁外，否则互锁；
        # 事务内本连接已持有 Question 行锁，只能有限等待，否则会与后台写互相卡住。
        if blocking:
            self.drain(timeout=self.DRAIN_TIMEOUT if _in_transaction() else None)
        with self.lock:
            # Retry frozen batches before making a new one. Never discard on failure.
            for key,body in list(self.inflight.items()):
                if key in self.pending_ids: continue
                self._write(body,blocking=True)
            if not (self.events or len(self.traces)>self.frozen_trace_count or checkpoint or final or materialize): return
            self.ordinal+=1
            body={'id':uuid.uuid4().hex,'question':str(self.question_id),'attempt':self.attempt,
                  'ordinal':self.ordinal,'events':copy.deepcopy(self.events),
                  'traces':[{key:copy.deepcopy(getattr(row,key)) for key in TRACE_FIELDS} for row in self.traces],
                  'snapshot':copy.deepcopy(self.audit.snapshot()),'final':final,'materialize':final or materialize}
            # Journal first, then move from pending to retained in-flight storage.
            journal(body)
            self.inflight[body['id']]=body
            self.events.clear(); self.frozen_trace_count=len(self.traces)
            self._write(body,blocking=blocking)

    def _ack(self, key):
        with self.lock:
            body=self.inflight.pop(key,None)
            if body and body['final']: self.traces.clear();self.frozen_trace_count=0


def current_buffer():
    from .contracts import current_budget
    return getattr(current_budget.get(),'event_buffer',None)


def recover_batches(limit=32):
    """Run before worker admissions and during maintenance; no public replay after lease loss."""
    from .live_stream import recover_frames
    from .delivery import recover_deliveries
    recover_frames(limit=limit)
    recover_deliveries(limit=limit)
    count=0
    for path in sorted(spool_root().glob('*.batch'))[:limit]:
        try:
            if path.is_symlink(): raise OSError('AUDIT_SPOOL_UNSAFE')
            body=signing.loads(path.read_text(encoding='utf-8'),salt=SALT,max_age=180*86400)
            write_batch(body,lambda:None)
            count+=1
        except (DatabaseError,OSError):
            logger.warning('AUDIT_BATCH_RETRY_PENDING')
            break
        except Exception:
            logger.error('AUDIT_BATCH_RECOVERY_INVALID')
            # Keep corrupt entries for investigation; do not silently drop audit.
    from .models import CyberJob
    for checkpoint in CyberAuditCheckpoint.objects.filter(state='RUNNING').select_related('question').order_by('updated_at')[:limit]:
        if not CyberJob.objects.filter(kind='QUESTION',object_id=str(checkpoint.question_id),state='RUNNING',
                attempts=checkpoint.attempt,lease_until__gt=timezone.now()).exists():
            CyberAuditCheckpoint.objects.filter(pk=checkpoint.pk,state='RUNNING').update(state='INTERRUPTED')
    return count


def persistence_for(question):
    rows=[]
    for row in question.audit_checkpoints.order_by('attempt'):
        snapshot=diagnostics=None
        state=row.state
        if state=='INTERRUPTED':
            try: snapshot,diagnostics=checkpoint_data(row)
            except ValueError: state='INVALID'
        rows.append({'attempt':row.attempt,'state':state,'batch_count':len(row.batches),
            'ordinal':row.ordinal,'updated_at':row.updated_at,
            'checkpoint_diagnostics':diagnostics,'checkpoint':snapshot})
    return rows
