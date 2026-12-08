"""Resident question execution. ORM/tool calls stay off the asyncio loop."""
import asyncio
from concurrent.futures import CancelledError
from contextvars import ContextVar
from contextlib import contextmanager
from threading import Lock

current_execution = ContextVar('cyber_execution', default=None)


class Execution:
    """One question owns its cancellation and pending I/O; never shared between turns."""
    def __init__(self, loop, pool, question_id=None):
        self.loop = loop
        self.pool = pool
        self.question_id = question_id
        self._active_nodes = 0
        self.reason = None
        self._pending = set()
        self._lock = Lock()

    @property
    def busy(self):
        with self._lock:
            return self._active_nodes > 0

    @contextmanager
    def node(self):
        with self._lock:
            self.check()
            self._active_nodes += 1
        try:
            yield
        finally:
            with self._lock:
                self._active_nodes -= 1

    def check(self):
        if self.reason:
            raise ValueError(self.reason)

    def stop(self, reason='CANCELLED'):
        with self._lock:
            self.reason = self.reason or reason
            pending = tuple(self._pending)
        for future in pending:
            future.cancel()

    def submit(self, coroutine):
        with self._lock:
            if self.reason:
                coroutine.close()
                raise ValueError(self.reason)
            future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
            self._pending.add(future)
        future.add_done_callback(self._discard)
        return future

    def _discard(self, future):
        with self._lock:
            self._pending.discard(future)

    def call(self, coroutine):
        """Called by sync graph/ORM threads, never by the event-loop thread."""
        future = self.submit(coroutine)
        try:
            return future.result()
        except CancelledError:
            raise ValueError(self.reason or 'CANCELLED') from None
        finally:
            self._discard(future)


async def db_call(function, *args, **kwargs):
    def invoke():
        from django.db import close_old_connections
        close_old_connections()
        try:
            return function(*args, **kwargs)
        finally:
            close_old_connections()
    return await asyncio.to_thread(invoke)
