"""MOD-443: shared finite execution budget, without orchestration dependencies."""
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import Lock, local
from contextlib import contextmanager
from functools import wraps

current_budget = ContextVar('cyber_budget', default=None)


@dataclass
class Budget:
    deadline_monotonic: float
    llm_remaining: int = 12
    tool_remaining: int = 8
    max_parallel: int = 2
    cancelled: bool = False
    check_cancelled: object = None
    charge: object = None
    # When installed, an LLM reservation is persisted by mark_request together
    # with its dispatch checkpoint, before the transport sends any bytes.
    dispatch_charge: object = field(default=None, repr=False, kw_only=True)
    record: object = None
    audit: object = None
    privacy_retries_remaining: int = 1
    _lock: object = field(default_factory=Lock, repr=False)
    _timing_lock: object = field(default_factory=Lock, repr=False)
    _timings: dict = field(default_factory=dict, repr=False)
    _sql_scope: object = field(default_factory=local, repr=False)
    _cancel_checked_at: float = field(default=float('-inf'), repr=False)
    _cancelled_cached: bool = field(default=False, repr=False)
    query_vectors: dict = field(default_factory=dict, repr=False)
    vector_locks: dict = field(default_factory=dict, repr=False)
    retrieval_lock: object = field(default_factory=Lock, repr=False)
    publication_catalogs: dict = field(default_factory=dict, repr=False)
    evidence_passages: dict = field(default_factory=dict, repr=False)

    def check(self):
        from .runtime import current_execution
        execution = current_execution.get()
        if execution:
            execution.check()
        now = time.monotonic()
        if self.check_cancelled and (not execution or now - self._cancel_checked_at >= .25):
            self._cancelled_cached = self._cancelled_cached or bool(self.check_cancelled())
            self._cancel_checked_at = now
        if self.cancelled or self._cancelled_cached:
            raise ValueError('CANCELLED')
        if time.monotonic() >= self.deadline_monotonic:
            raise ValueError('DEADLINE_EXCEEDED')

    def can_start(self, *, calls=1, reserve=0, seconds=20, kind='llm'):
        self.check()
        with self._lock:
            remaining = self.llm_remaining if kind == 'llm' else self.tool_remaining
            return remaining >= calls + reserve and self.deadline_monotonic - time.monotonic() >= seconds

    def add_timing(self, name, seconds, count=1):
        with self._timing_lock:
            total, previous = self._timings.get(name, (0, 0))
            self._timings[name] = (min(1000000, total + max(0, int(seconds * 1000))), min(1000000, previous + count))

    def timings(self):
        with self._timing_lock:
            return dict(self._timings)

    @contextmanager
    def measure_sql(self):
        if getattr(self._sql_scope, 'active', False):
            yield
            return
        from django.db import connection
        def measure(execute, sql, params, many, context):
            started = time.perf_counter()
            failed = False
            try:
                return execute(sql, params, many, context)
            except BaseException:
                failed = True
                raise
            finally:
                seconds = time.perf_counter() - started
                from .performance import transaction_statement
                control = transaction_statement(sql)
                if control:
                    if self.audit:
                        self.audit.transaction(control, seconds, failed)
                else:
                    self.add_timing('db_query', seconds)
                    if self.audit:
                        self.audit.sql(sql, many=many, seconds=seconds, failed=failed, vendor=connection.vendor)
        self._sql_scope.active = True
        originals = {}
        # Django commit()/rollback() do not pass through execute_wrapper.
        if self.audit:
            for kind in ('commit', 'rollback'):
                original = getattr(connection, kind)
                originals[kind] = original
                def measured_transaction(*args, _kind=kind, _original=original, **kwargs):
                    tick = time.perf_counter()
                    failed = False
                    try:
                        return _original(*args, **kwargs)
                    except BaseException:
                        failed = True
                        raise
                    finally:
                        self.audit.transaction(_kind, time.perf_counter() - tick, failed)
                setattr(connection, kind, measured_transaction)
        try:
            with connection.execute_wrapper(measure):
                yield
        finally:
            for kind, original in originals.items():
                setattr(connection, kind, original)
            self._sql_scope.active = False

    def consume(self, kind, *, reserve=0, provider_request=False):
        with self._lock:
            self.check()
            key = 'llm_remaining' if kind == 'llm' else 'tool_remaining'
            if getattr(self, key) <= reserve:
                if reserve:
                    raise ValueError('TASK_BUDGET_INSUFFICIENT')
            if getattr(self, key) <= 0:
                raise ValueError('BUDGET_EXHAUSTED')
            if self.charge and not (kind == 'llm' and provider_request and self.dispatch_charge):
                self.charge(key)
            setattr(self, key, getattr(self, key) - 1)


def measured_sql(function):
    @wraps(function)
    def invoke(*args, **kwargs):
        budget = current_budget.get()
        if budget:
            with budget.measure_sql():
                return function(*args, **kwargs)
        return function(*args, **kwargs)
    return invoke
