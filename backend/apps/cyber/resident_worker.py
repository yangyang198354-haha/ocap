"""Resident async scheduling; blocking ORM/tools use a thread bridge."""
import asyncio
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import time
import os
import signal
import logging
from threading import current_thread, main_thread
from django.db import OperationalError
from django.utils import timezone
from .async_provider import ProviderPool
from .jobs import claim_job, claim_questions, execute_job, renew_question_lease, finish_question_job, LEASE_RENEW_INTERVAL
from .models import CyberQuestion, CyberJob, CyberDocument
from .runtime import Execution, current_execution, db_call

POLL_SECONDS = .2
HOT_POLL_SECONDS = .05
CLEANUP_GRACE_SECONDS = 15


async def try_claim(function, *args, **kwargs):
    """Only rolled-back lock conflicts may be deferred to the next scan."""
    try:
        return await db_call(function, *args, **kwargs)
    except OperationalError as error:
        if not error.args or error.args[0] not in (1205, 1213):
            raise
        logging.getLogger(__name__).warning('CYBER_CLAIM_LOCK_RETRY')
        return None


def configure_database_reuse():
    # This command is a separate process: web request connection settings are untouched.
    from django.db import connections
    for config in connections.settings.values():
        if config['ENGINE'] == 'django.db.backends.mysql':
            config['CONN_MAX_AGE'] = 60
            config['CONN_HEALTH_CHECKS'] = True


def question_status(job):
    question = CyberQuestion.objects.filter(pk=job.object_id).first()
    owner = CyberJob.objects.filter(pk=job.pk, attempts=job.attempts,
                                   state='RUNNING', lease_until__gt=timezone.now()).exists()
    return question, owner


def run_question(job, execution):
    from django.db import connections
    token = current_execution.set(execution)
    try:
        return execute_job(job.pk, claimed=job)
    finally:
        current_execution.reset(token)
        connections.close_all()


@dataclass
class QuestionTask:
    job: object
    execution: Execution
    task: asyncio.Task
    deadline: float
    renewed_at: float
    stopping_at: float | None = None


def poll_child(job, process, deadline):
    """Only INGEST/RISK enter this hard-isolation boundary."""
    expired = time.monotonic() >= deadline
    if process.poll() is None and expired:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if process.poll() is None:
        return False
    if expired or process.returncode:
        code = 'TASK_TIMEOUT' if expired else 'TASK_FAILED'
        changed = CyberJob.objects.filter(pk=job.pk, state='RUNNING', attempts=job.attempts).update(
            state='FAILED', error_code=code, lease_until=None)
        if job.kind == 'INGEST' and changed:
            CyberDocument.objects.filter(pk=job.object_id, revision=job.revision, state='QUEUED').update(
                state='FAILED', error_code=code, active=False)
    return True


class ResidentWorker:
    def __init__(self, *, limit=None):
        if limit is None:
            limit = 2 if os.environ.get('CYBER_QUESTION_CONCURRENCY') == '2' else 1
        if limit not in (1, 2):
            raise ValueError('invalid question capacity')
        self.limit = limit
        self.pool = ProviderPool()
        self.questions = {}
        self.children = {}
        self.quarantined = []
        self.stopping = asyncio.Event()
        self.next_maintenance = 0
        self.last_question_at = float('-inf')
        self.wake_cursor = '0-0'
        self.last_wake = None

    async def idle_wait(self):
        from .live_stream import enabled, wait_question_ready
        delay = HOT_POLL_SECONDS if time.monotonic() - self.last_question_at < 2 else POLL_SECONDS
        if not self.quarantined and enabled():
            # Keep the event loop available for leases, diagnostics and shutdown.
            self.wake_cursor, wake = await asyncio.to_thread(wait_question_ready, self.wake_cursor, delay)
            if wake:
                self.last_wake = wake
        else:
            await asyncio.sleep(delay)

    async def start_question(self, job):
        question, owner = await db_call(question_status, job)
        if not owner:
            return
        now = time.monotonic()
        remaining = max(0, (question.deadline_at - timezone.now()).total_seconds()) if question and question.deadline_at else 90
        execution = Execution(asyncio.get_running_loop(), self.pool, question_id=job.object_id)
        execution.claim_times = getattr(job, '_claim_times', None)
        execution.last_wake = self.last_wake
        execution.question_limit = self.limit
        task = asyncio.create_task(asyncio.to_thread(run_question, job, execution))
        self.questions[job.pk] = QuestionTask(job, execution, task, now + remaining, now)

    async def poll_question(self):
        for current in list(self.questions.values()):
            await self._poll_one(current)

    async def _poll_one(self, current):
        if (current.task.done() and not current.execution.busy and not current.task.cancelled()
                and current.task.exception() is None and current.task.result() is True):
            # The worker committed the final audit and its lease together.
            del self.questions[current.job.pk]
            self.last_question_at = time.monotonic()
            return
        now = time.monotonic()
        question, owner = await db_call(question_status, current.job)
        reason = None
        if question is None or question.state == 'CANCELLED':
            reason = 'CANCELLED'
        elif question.state in ('FAILED', 'DISCONNECTED'):
            reason = 'CANCELLED'  # Stop I/O without overwriting the committed failure.
        elif not owner and question.state == 'COMPLETE':
            pass  # The worker may still be closing its DB connection.
        elif not owner:
            reason = 'CANCELLED'
        elif now >= current.deadline:
            reason = 'DEADLINE_EXCEEDED'
        elif now - current.renewed_at >= LEASE_RENEW_INTERVAL:
            if not await db_call(renew_question_lease, current.job):
                reason = 'CANCELLED'
            current.renewed_at = now
        if reason and current.stopping_at is None:
            if owner:
                await db_call(finish_question_job, current.job, reason)
            current.execution.stop(reason)
            current.stopping_at = now
        if current.task.done() and not current.execution.busy:
            try:
                current.task.result()
            except (Exception, asyncio.CancelledError):
                await db_call(finish_question_job, current.job, 'TASK_FAILED')
            else:
                await db_call(finish_question_job, current.job)
            del self.questions[current.job.pk]
            self.last_question_at = time.monotonic()
        elif current.stopping_at is not None and now - current.stopping_at >= CLEANUP_GRACE_SECONDS:
            # Python cannot safely kill a thread. Fence it, pause admissions and drain.
            # Never accumulate abandoned question threads or kill unrelated requests.
            self.quarantined.append(current)
            logging.getLogger(__name__).warning("QUESTION_DRAINING")
            del self.questions[current.job.pk]

    async def admit_questions(self, reserve_tool):
        slots = self.limit - len(self.questions)
        if slots <= 0 or self.quarantined or self.stopping.is_set():
            return
        jobs = await try_claim(claim_questions, slots, limit=self.limit, reserve_tool=reserve_tool)
        for job in jobs or ():
            await self.start_question(job)

    async def stop_questions(self):
        active = list(self.questions.values())
        for item in active:
            item.execution.stop('CANCELLED')
        results = await asyncio.gather(
            *(db_call(finish_question_job, item.job, 'CANCELLED') for item in active),
            return_exceptions=True)
        await asyncio.gather(*(item.task for item in active + self.quarantined), return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException):
                raise result

    async def maintenance(self):
        from .observation_logs import flush_diagnostics
        from .audit_buffer import recover_batches
        from django.core.management import call_command
        try:
            await db_call(recover_batches)
            await db_call(flush_diagnostics)
            await db_call(call_command, 'cleanup_cyber', batch_size=100, verbosity=0)
        except Exception:
            # Diagnostic/retention maintenance must not cancel an active conversation.
            logging.getLogger(__name__).warning('MAINTENANCE_FAILED')

    async def run(self, *, once=False):
        from .live_stream import enabled as streams_enabled
        maintenance = None
        configure_database_reuse()
        from .audit_buffer import recover_batches
        loop = asyncio.get_running_loop()
        loop.set_default_executor(ThreadPoolExecutor(max_workers=8, thread_name_prefix='cyber'))
        # Compile once before accepting questions, outside the first user's deadline.
        from .graph import compiled_graph
        compiled_graph()
        await db_call(recover_batches)
        handlers = []
        # Unix signal handlers can only be installed by the main thread.
        signals = (signal.SIGTERM, signal.SIGINT) if current_thread() is main_thread() else ()
        for signum in signals:
            try:
                loop.add_signal_handler(signum, self.stopping.set)
                handlers.append(signum)
            except (NotImplementedError, ValueError):
                pass  # Windows/test loops do not support Unix signal handlers.
        try:
            while not self.stopping.is_set():
                await self.poll_question()
                finished = [item for item in self.quarantined if item.task.done() and not item.execution.busy]
                for item in finished:
                    try:
                        item.task.result()
                    except (Exception, asyncio.CancelledError):
                        pass
                    self.quarantined.remove(item)
                for kind, (job, process, deadline) in list(self.children.items()):
                    if await db_call(poll_child, job, process, deadline):
                        del self.children[kind]
                await self.admit_questions(streams_enabled())
                for kind in ('INGEST', 'RISK'):
                    if kind in self.children:
                        continue
                    job = await try_claim(claim_job, kind)
                    if job is None:
                        continue
                    # Windows 的 NUL 会被 Django 识别成终端并触发控制台注册表读取。
                    # 单任务命令无正常输出，Windows 下沿用父进程的输出流。
                    process = subprocess.Popen([
                        sys.executable, 'manage.py', 'run_cyber_worker', '--job-id', str(job.pk),
                        '--settings=' + os.environ['DJANGO_SETTINGS_MODULE'],
                    ], stdout=None if os.name == 'nt' else subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    self.children[kind] = (job, process, time.monotonic() + (300 if kind == 'INGEST' else 30))
                if time.monotonic() >= self.next_maintenance and (maintenance is None or maintenance.done()):
                    if maintenance is not None:
                        maintenance.result()
                    maintenance = asyncio.create_task(self.maintenance())
                    self.next_maintenance = time.monotonic() + 60
                if once and not self.questions and not self.children and not self.quarantined:
                    return
                # Wake as soon as the current question finishes. For a short
                # interval after it, prioritize a follow-up without increasing
                # polling frequency on a long-idle server.
                pending = [item.task for item in self.questions.values() if not item.task.done()]
                if len(self.questions) < self.limit:
                    await self.idle_wait()
                elif pending:
                    await asyncio.wait(pending, timeout=POLL_SECONDS, return_when=asyncio.FIRST_COMPLETED)
                else:
                    await asyncio.sleep(POLL_SECONDS)
        finally:
            for signum in handlers:
                loop.remove_signal_handler(signum)
            try:
                await self.stop_questions()
            finally:
                try:
                    for job, process, _ in self.children.values():
                        await db_call(poll_child, job, process, float('-inf'))
                    if maintenance:
                        await maintenance
                finally:
                    await self.pool.aclose()
