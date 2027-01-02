"""Bounded per-attempt audit facts. Never retain SQL, parameters or model text."""
import hashlib
import inspect
import re
import time
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from functools import wraps
from threading import RLock

from django.utils import timezone

active_operation = ContextVar('cyber_audit_operation', default=None)
active_record = ContextVar('cyber_audit_record', default=None)
active_stage = ContextVar('cyber_audit_stage', default=None)

PURPOSES = {
    'search': 'knowledge', 'query_skill': 'business', 'fetch_passages': 'business', 'business_source': 'business',
    'business_version': 'business', 'validate_sources': 'source_validation',
    'eligible': 'permissions', 'require_eligible': 'permissions',
    'charge': 'scheduling', 'stale': 'scheduling', 'check': 'scheduling',
    'load_context': 'context', 'prepare_context': 'context',
    '_emit_process': 'audit', '_record_detail_locked': 'audit',
    'record_diagnostic': 'audit', 'flush_traces': 'audit',
    'save_orchestration': 'audit', 'flush': 'draft',
    'apply_batch': 'audit', '_emit_process_batch_locked': 'audit',
    'node_publish': 'publish', 'terminal': 'publish',
}


def transaction_statement(sql):
    statement = str(sql).strip().upper()
    for prefix, kind in (('ROLLBACK TO', 'savepoint_rollback'), ('RELEASE', 'savepoint_release'),
                         ('SAVEPOINT', 'savepoint'), ('BEGIN', 'begin'),
                         ('START TRANSACTION', 'begin'), ('COMMIT', 'commit'), ('ROLLBACK', 'rollback')):
        if statement == prefix or statement.startswith(prefix + ' '):
            return kind
    return None


def collector():
    from .contracts import current_budget
    budget = current_budget.get()
    return getattr(budget, 'audit', None)


def _stamp():
    return timezone.now().isoformat(timespec='milliseconds')


def _code(error):
    from .observability import safe_code
    return safe_code(str(error))


class ExecutionAudit:
    MAX_OPERATIONS = 256
    MAX_SQL_GROUPS = 1024

    def __init__(self, *, attempt, queued_at, started=None, started_at=None):
        self.started = time.perf_counter() if started is None else started
        self.started_at = started_at or timezone.now()
        self.attempt = attempt or 1
        self.admission_offset_ms = max(0, (self.started_at - queued_at).total_seconds() * 1000)
        # A retry has no durable re-enqueue timestamp in the legacy job schema.
        self.queue_ms = self.admission_offset_ms if self.attempt == 1 else None
        self.lock = RLock()
        self.operations = []
        self.stages = {}
        self.groups = {}
        self.sql_count = 0
        self.sql_ms = 0.0
        self.transactions = {kind: {'count': 0, 'elapsed_ms': 0.0, 'failures': 0}
                             for kind in ('begin', 'commit', 'rollback', 'savepoint', 'savepoint_release', 'savepoint_rollback')}
        self.dropped_operations = 0
        self.overflow_sql = 0
        self.first_event_ms = None
        self.task_work_ms = 0.0
        self.final_answer_ms = None
        self.finished = None
        self.finished_at = None
        self.decisions = []
        self._sequence = 0
        self.counters = {'logical_queries': 0, 'external_requests': 0, 'model_requests': 0, 'experts': 0}
        self.experts = set()

    def offset(self):
        return max(0, (time.perf_counter() - self.started) * 1000)

    def begin(self, name, *, kind='operation', stage=None, task_id=None, actor=None, **facts):
        from .observability import scope
        observation = scope.get()
        stage = stage or active_stage.get() or (observation[2] if observation else 'initialization')
        task_id = task_id or (observation[3] if observation else None)
        with self.lock:
            parent = next((r for r in reversed(self.operations) if r['id'] == active_operation.get()), None)
            actor = actor or (parent['actor'] if parent else 'coordinator')
            self._sequence += 1
            if kind == 'query':
                self.counters['logical_queries'] += 1
            if name == 'delegate' and actor not in self.experts:
                self.experts.add(actor)
                self.counters['experts'] = len(self.experts)
            row = {'id': f'a{self.attempt}-o{self._sequence}', 'parent_id': active_operation.get(),
                   'kind': kind, 'name': name, 'stage': stage, 'task_id': task_id,
                   'actor': actor, 'started_at': _stamp(), 'ended_at': None,
                   'offset_ms': round(self.offset(), 3), 'elapsed_ms': None,
                   'status': 'RUNNING', **facts, '_tick': time.perf_counter()}
            if row['parent_id'] is None and kind != 'stage' and stage in self.stages:
                row['parent_id'] = self.stages[stage]['id']
            if len(self.operations) < self.MAX_OPERATIONS:
                self.operations.append(row)
            else:
                self.dropped_operations += 1
            return row

    def end(self, row, error=None):
        with self.lock:
            if row.get('ended_at'):
                return
            row['elapsed_ms'] = round(max(0, (time.perf_counter() - row.pop('_tick')) * 1000), 3)
            row['ended_at'] = _stamp()
            if row['name'] == 'delegate':
                self.task_work_ms += row['elapsed_ms']
            if error is not None:
                row['code'] = _code(error)
                status = getattr(error, 'http_status', None)
                if row['kind'] == 'external_request' and type(status) is int and 100 <= status <= 599:
                    row['http_status'] = status
                row['status'] = 'CANCELLED' if str(error) == 'CANCELLED' else 'FAILED'
            elif row['status'] == 'RUNNING':
                row['status'] = 'COMPLETE'

    @contextmanager
    def operation(self, name, **facts):
        row = self.begin(name, **facts)
        token = active_operation.set(row['id'])
        record_token = active_record.set(row)
        stage_token = active_stage.set(row['stage'])
        try:
            yield row
        except GeneratorExit:
            self.end(row, ValueError('CANCELLED'))
            raise
        except BaseException as error:
            self.end(row, error)
            raise
        finally:
            self.end(row)
            active_operation.reset(token)
            active_record.reset(record_token)
            active_stage.reset(stage_token)

    def stage(self, stage, status):
        if status == 'STARTED':
            self.stages[stage] = self.begin(stage, kind='stage', stage=stage,
                                            actor='reviewers' if stage == 'review' else 'coordinator')
            self.stages[stage]['parent_id'] = None
            current = active_record.get()
            if current is not None and current['stage'] == stage:
                current['parent_id'] = self.stages[stage]['id']
        elif stage in self.stages:
            self.end(self.stages[stage])

    def decision(self, stage, code, **facts):
        with self.lock:
            if len(self.decisions) < 128:
                self.decisions.append({'stage': stage, 'code': code, 'occurred_at': _stamp(), **facts})

    def mark_first_event(self):
        with self.lock:
            if self.first_event_ms is None:
                self.first_event_ms = round(self.offset(), 3)

    def finish(self, state):
        # Called at the result persistence boundary, before diagnostics are flushed.
        with self.lock:
            if self.finished is not None:
                return
            self.finished = self.offset()
            self.finished_at = _stamp()
            if state == 'COMPLETE':
                self.final_answer_ms = round(self.finished, 3)
            for row in self.operations:
                if row['ended_at'] is None:
                    row['status'] = 'COMPLETE' if state == 'COMPLETE' else 'CANCELLED' if state == 'CANCELLED' else 'FAILED'
                    self.end(row)

    def sql(self, sql, *, many, seconds, failed, vendor):
        from .observability import scope
        observation = scope.get()
        purpose, location = 'unclassified', 'unknown'
        frame = inspect.currentframe().f_back
        try:
            for _ in range(40):
                if frame is None:
                    break
                filename = frame.f_code.co_filename.replace('\\', '/')
                if '/apps/' in filename and not filename.endswith(('/performance.py', '/contracts.py')):
                    relative = 'apps/' + filename.split('/apps/', 1)[1]
                    if location == 'unknown':
                        location = f'{relative}:{frame.f_lineno}:{frame.f_code.co_name}'
                    if frame.f_code.co_name in PURPOSES:
                        purpose = ('business' if relative == 'apps/cyber/public_evidence.py'
                                   else PURPOSES[frame.f_code.co_name])
                        location = f'{relative}:{frame.f_lineno}:{frame.f_code.co_name}'
                        break
                frame = frame.f_back
        finally:
            del frame
        # Only the hash survives. No literal, bound parameter or SQL text is persisted.
        normalized = re.sub(r"'(?:''|[^'])*'|\b\d+(?:\.\d+)?\b", '?', str(sql))
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        command = normalized.split(' ', 1)[0].upper() if normalized else 'OTHER'
        command = command if command in {'SELECT', 'INSERT', 'UPDATE', 'DELETE'} else 'OTHER'
        tables = sorted(set(re.findall(r'(?i)\b(?:FROM|JOIN|INTO|UPDATE)\s+["`\[]?([a-zA-Z_][a-zA-Z_0-9]*)', normalized)))[:12]
        stage = active_stage.get() or (observation[2] if observation else 'initialization')
        task = observation[3] if observation else None
        fingerprint = hashlib.sha256(normalized.encode()).hexdigest()[:24]
        key = (stage, task, purpose, location, fingerprint, command, vendor)
        elapsed = max(0, seconds * 1000)
        with self.lock:
            self.sql_count += 1
            self.sql_ms += elapsed
            if key not in self.groups and len(self.groups) >= self.MAX_SQL_GROUPS:
                self.overflow_sql += 1
                key = ('all', None, 'overflow', 'group_limit', 'overflow', 'OTHER', vendor)
                tables = []
            group = self.groups.setdefault(key, {'stage': key[0], 'task_id': key[1], 'purpose': key[2],
                'location': key[3], 'fingerprint': key[4], 'command': key[5], 'database': key[6],
                'tables': tables, 'count': 0, 'elapsed_ms': 0.0, 'max_ms': 0.0, 'failures': 0, 'batch_count': 0})
            group['count'] += 1
            group['elapsed_ms'] += elapsed
            group['max_ms'] = max(group['max_ms'], elapsed)
            group['failures'] += int(failed)
            group['batch_count'] += int(many)

    def transaction(self, kind, seconds, failed):
        with self.lock:
            row = self.transactions[kind]
            row['count'] += 1
            row['elapsed_ms'] += max(0, seconds * 1000)
            row['failures'] += int(failed)

    def snapshot(self):
        with self.lock:
            operations = [{k: v for k, v in row.items() if not k.startswith('_')} for row in self.operations]
            groups = [{**g, 'elapsed_ms': round(g['elapsed_ms'], 3), 'max_ms': round(g['max_ms'], 3),
                       'average_ms': round(g['elapsed_ms'] / g['count'], 3)} for g in self.groups.values()]
            # Union of actual phase intervals, clipped to the result boundary.
            intervals = sorted((r['offset_ms'], min(self.finished or self.offset(), r['offset_ms'] + (r['elapsed_ms'] or 0)))
                               for r in operations if r['kind'] == 'stage')
            covered, right = 0, 0
            for start, end in intervals:
                covered += max(0, end - max(start, right))
                right = max(right, end)
            elapsed = self.finished
            return {'version': 2, 'attempt': self.attempt, 'started_at': self.started_at.isoformat(timespec='milliseconds'),
                'ended_at': self.finished_at, 'queue_ms': round(self.queue_ms, 3) if self.queue_ms is not None else None,
                'execution_ms': round(elapsed, 3) if elapsed is not None else None,
                'total_ms': round(self.admission_offset_ms + elapsed, 3) if elapsed is not None else None,
                'first_event_ms': self.first_event_ms, 'final_answer_ms': self.final_answer_ms,
                'unattributed_ms': round(max(0, elapsed - covered), 3) if elapsed is not None else None,
                'operations': operations, 'decisions': list(self.decisions), 'counters': dict(self.counters),
                'task_work_ms': round(self.task_work_ms, 3),
                'sql': {'count': self.sql_count, 'elapsed_ms': round(self.sql_ms, 3),
                        'groups': sorted(groups, key=lambda g: -g['count']), 'overflow_count': self.overflow_sql,
                        'transactions': {k: {**v, 'elapsed_ms': round(v['elapsed_ms'], 3)} for k, v in self.transactions.items()},
                        'scope': 'answer_and_graph_excluding_summary_write'},
                'limits': {'operations_dropped': self.dropped_operations, 'sql_group_limit': self.MAX_SQL_GROUPS}}


def audited(name, *, kind='operation', actor=None):
    """Works for both normal and streaming operations; closes on error/cancel."""
    def decorate(function):
        def context(args, kwargs):
            audit = collector()
            if audit is None:
                return nullcontext({})
            facts = {'actor': actor} if actor else {}
            if kind == 'external_request':
                bound = inspect.signature(function).bind(*args, **kwargs)
                provider = bound.arguments.get('kind')
                facts.update(provider=provider, dispatched=False)
            return audit.operation(name, kind=kind, **facts)
        @wraps(function)
        def call(*args, **kwargs):
            with context(args, kwargs) as row:
                result = function(*args, **kwargs)
                if row and kind == 'query':
                    row['returned_count'] = len(result)
                    row['status'] = 'COMPLETE' if result else 'NO_EVIDENCE'
                if row and name == 'privacy_discovery':
                    row['entity_count'] = len(result)
                return result
        @wraps(function)
        def stream(*args, **kwargs):
            with context(args, kwargs):
                yield from function(*args, **kwargs)
        return stream if inspect.isgeneratorfunction(function) else call
    return decorate


def update_current(**facts):
    audit = collector()
    if audit:
        with audit.lock:
            row = active_record.get()
            if row is not None:
                row.update(facts)


def mark_request(kind=None, *, model=None):
    audit = collector()
    if not audit:
        return
    if kind is None:
        row = active_record.get() or {}
        kind = row.get('provider')
    if not kind:
        return
    from .conf import provider_config
    from .prompts import VERSION as PROMPT_VERSION
    with audit.lock:
        row = active_record.get() or {}
        if not row.get('dispatched'):
            audit.counters['external_requests'] += 1
            audit.counters['model_requests'] += int(kind == 'LLM')
    update_current(dispatched=True, model=model if model is not None else provider_config(kind).get('model', ''),
                   **({'prompt_version': PROMPT_VERSION} if kind == 'LLM' else {}))
    from .audit_buffer import current_buffer
    buffer=current_buffer()
    if buffer:
        # Async transports invoke this on a DB thread; collect that connection too.
        from .contracts import current_budget
        budget=current_budget.get()
        with budget.measure_sql():
            if kind == 'LLM' and budget.dispatch_charge:
                budget.dispatch_charge()
            else:
                buffer.flush(checkpoint=True)


def audits_for(question):
    # Kept separate from public process data and legacy diagnostics.
    return [row.details for row in question.traces.filter(tool='execution_audit').order_by('pk')
            if validate_snapshot(row.details)]


def validate_snapshot(data):
    """Closed export/storage schema; no arbitrary nested diagnostic fields."""
    import math
    root = {'version', 'attempt', 'started_at', 'ended_at', 'queue_ms', 'execution_ms', 'total_ms',
            'first_event_ms', 'final_answer_ms', 'unattributed_ms', 'operations', 'decisions', 'sql', 'limits', 'counters', 'task_work_ms'}
    op_keys = {'id', 'parent_id', 'kind', 'name', 'stage', 'task_id', 'actor', 'started_at', 'ended_at',
               'offset_ms', 'elapsed_ms', 'status', 'code', 'provider', 'model', 'returned_count',
               'source', 'storage', 'method', 'limit', 'scan_limit', 'start', 'end', 'candidate_count',
               'truncated', 'minimum_cosine', 'minimum_coverage', 'access_scope', 'reference_count', 'locking'}
    op_keys |= {'dispatched', 'prompt_version', 'dns_ms', 'headers_ms', 'first_delta_ms', 'references', 'entity_count'}
    op_keys |= {'candidate_hash', 'quote_hash'}
    op_keys |= {'ocr_image_count'}
    op_keys |= {'query_hash','ranking_mode'}
    op_keys |= {'cache_hit', 'http_status'}
    op_keys |= {'date_facts','evidence_input_hash'}
    op_keys |= {'prompt_hash','contract_hash','claim_count','gap_count'}
    decision_keys = {'stage', 'code', 'occurred_at', 'expert', 'task_id', 'skill', 'depends_on',
                     'status', 'citation_count', 'actions', 'domains', 'history_used', 'rule', 'mode', 'wait_ms', 'action', 'on_failure', 'completion'}
    decision_keys |= {'round','gaps','stop_reason','previous_digest','digest','added_tasks'}
    decision_keys |= {'request_hash'}
    group_keys = {'stage', 'task_id', 'purpose', 'location', 'fingerprint', 'command', 'database',
                  'tables', 'count', 'elapsed_ms', 'max_ms', 'failures', 'batch_count', 'average_ms'}
    def safe(value):
        if value is None or type(value) is bool:
            return True
        if type(value) in (float, int):
            return math.isfinite(value) and -1 <= value <= 1e15
        if isinstance(value, str):
            return len(value) <= 200 and not any(ord(c) < 32 for c in value)
        if isinstance(value, list):
            return len(value) <= 1025 and all(safe(v) for v in value)
        if isinstance(value, dict):
            return len(value) <= 40 and all(isinstance(k, str) and safe(v) for k, v in value.items())
        return False
    try:
        if not isinstance(data, dict) or set(data) != root or data['version'] != 2 or type(data['attempt']) is not int or not 1 <= data['attempt'] <= 100:
            return False
        if not safe(data) or len(data['operations']) > 256 or len(data['decisions']) > 128:
            return False
        sql = data['sql']
        if set(sql) != {'count', 'elapsed_ms', 'groups', 'overflow_count', 'transactions', 'scope'} or len(sql['groups']) > 1025:
            return False
        if set(sql['transactions']) != {'begin', 'commit', 'rollback', 'savepoint', 'savepoint_release', 'savepoint_rollback'} or any(set(t) != {'count', 'elapsed_ms', 'failures'} for t in sql['transactions'].values()):
            return False
        if set(data['limits']) != {'operations_dropped', 'sql_group_limit'}:
            return False
        if set(data['counters']) != {'logical_queries', 'external_requests', 'model_requests', 'experts'}:
            return False
        if any(set(r) - op_keys for r in data['operations']) or any(set(r) - decision_keys for r in data['decisions']) or any(set(r) != group_keys for r in sql['groups']):
            return False
        from .passages import valid_reference, valid_images
        import re
        for operation in data['operations']:
            if 'http_status' in operation and (operation.get('kind') != 'external_request'
                    or type(operation['http_status']) is not int or not 100 <= operation['http_status'] <= 599):
                return False
            if 'date_facts' in operation:
                from .evidence_dates import valid_audit_facts
                if not valid_audit_facts(operation['date_facts']):return False
            if 'evidence_input_hash' in operation and not re.fullmatch('[a-f0-9]{64}',operation['evidence_input_hash']):return False
            if any(k in operation and not re.fullmatch('[a-f0-9]{64}',operation[k]) for k in ('prompt_hash','contract_hash')):return False
            if any(k in operation and (type(operation[k]) is not int or not 0<=operation[k]<=16) for k in ('claim_count','gap_count')):return False
            refs = operation.get('references', [])
            if len(refs) > (20 if operation.get('name') == 'business_query' else 5):
                return False
            for ref in refs:
                if operation.get('name') == 'business_query':
                    if set(ref) != {'post_id', 'evidence_hash', 'images'} or type(ref['post_id']) is not int or ref['post_id'] <= 0 or not re.fullmatch('[0-9a-f]{24}', ref['evidence_hash']) or not valid_images(ref['images']):
                        return False
                elif not {'document_id', 'revision', 'locator'} <= set(ref) or set(ref) - {'document_id', 'revision', 'locator', 'article', 'chunk_ids', 'excerpt_hash'} or not valid_reference(ref):
                    return False
        if any(r.get('kind') not in {'stage', 'operation', 'query', 'external_request'} or r.get('status') not in {'RUNNING', 'COMPLETE', 'NO_EVIDENCE', 'SKIPPED', 'FAILED', 'CANCELLED'} for r in data['operations']):
            return False
        if any('request_hash' in r and not re.fullmatch('[a-f0-9]{64}',r['request_hash']) for r in data['decisions']):return False
        return sum(g['count'] for g in sql['groups']) == sql['count']
    except (TypeError, KeyError, ValueError, AttributeError):
        return False
