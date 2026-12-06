"""MOD-443: shared finite execution budget, without orchestration dependencies."""
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import Lock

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
    record: object = None
    privacy_retries_remaining: int = 1
    _lock: object = field(default_factory=Lock, repr=False)

    def check(self):
        if self.cancelled or (self.check_cancelled and self.check_cancelled()):
            raise ValueError('CANCELLED')
        if time.monotonic() >= self.deadline_monotonic:
            raise ValueError('DEADLINE_EXCEEDED')

    def consume(self, kind):
        with self._lock:
            self.check()
            key = 'llm_remaining' if kind == 'llm' else 'tool_remaining'
            if getattr(self, key) <= 0:
                raise ValueError('BUDGET_EXHAUSTED')
            if self.charge:
                self.charge(key)
            setattr(self, key, getattr(self, key) - 1)
