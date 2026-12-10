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
from django.utils import timezone
from .async_provider import ProviderPool
from .jobs import claim_job, execute_job, renew_question_lease, finish_question_job, LEASE_RENEW_INTERVAL
from .models import CyberQuestion, CyberJob, CyberDocument
from .runtime import Execution, current_execution, db_call

POLL_SECONDS = .2
CLEANUP_GRACE_SECONDS = 15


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
        execute_job(job.pk)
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
    def __init__(self):
        self.pool = ProviderPool()
        self.question = None
        self.children = {}
        self.quarantined = []
        self.stopping = asyncio.Event()
        self.next_maintenance = 0

    async def start_question(self, job):
        question, _ = await db_call(question_status, job)
        now = time.monotonic()
        remaining = max(0, (question.deadline_at - timezone.now()).total_seconds()) if question and question.deadline_at else 90
        execution = Execution(asyncio.get_running_loop(), self.pool, question_id=job.object_id)
        task = asyncio.create_task(asyncio.to_thread(run_question, job, execution))
        self.question = QuestionTask(job, execution, task, now + remaining, now)

    async def poll_question(self):
        current = self.question
        if current is None:
            return
        now = time.monotonic()
        question, owner = await db_call(question_status, current.job)
        reason = None
        if question is None or question.state == 'CANCELLED':
            reason = 'CANCELLED'
        elif question.state in ('FAILED', 'DISCONNECTED'):
            reason = 'CANCELLED'  # Stop I/O without overwriting the committed failure.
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
            self.question = None
        elif current.stopping_at is not None and now - current.stopping_at >= CLEANUP_GRACE_SECONDS:
            # Python cannot safely kill a thread. Fence it, pause admissions and drain.
            # Never accumulate abandoned question threads or kill unrelated requests.
            self.quarantined.append(current)
            logging.getLogger(__name__).warning("QUESTION_DRAINING")
            self.question = None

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
        maintenance = None
        configure_database_reuse()
        from .audit_buffer import recover_batches
        loop = asyncio.get_running_loop()
        loop.set_default_executor(ThreadPoolExecutor(max_workers=8, thread_name_prefix='cyber'))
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
                for kind in ('QUESTION', 'INGEST', 'RISK'):
                    if kind == 'QUESTION' and (self.question or self.quarantined):
                        continue
                    if kind in self.children:
                        continue
                    job = await db_call(claim_job, kind)
                    if job is None:
                        continue
                    if kind == 'QUESTION':
                        await self.start_question(job)
                    else:
                        process = subprocess.Popen([
                            sys.executable, 'manage.py', 'run_cyber_worker', '--job-id', str(job.pk),
                            '--settings=' + os.environ['DJANGO_SETTINGS_MODULE'],
                        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        self.children[kind] = (job, process, time.monotonic() + (300 if kind == 'INGEST' else 30))
                if time.monotonic() >= self.next_maintenance and (maintenance is None or maintenance.done()):
                    if maintenance is not None:
                        maintenance.result()
                    maintenance = asyncio.create_task(self.maintenance())
                    self.next_maintenance = time.monotonic() + 60
                if once and self.question is None and not self.children and not self.quarantined:
                    return
                await asyncio.sleep(POLL_SECONDS)
        finally:
            for signum in handlers:
                loop.remove_signal_handler(signum)
            try:
                if self.question:
                    try:
                        await db_call(finish_question_job, self.question.job, 'CANCELLED')
                    finally:
                        self.question.execution.stop('CANCELLED')
                        await asyncio.gather(self.question.task, return_exceptions=True)
            finally:
                try:
                    for job, process, _ in self.children.values():
                        await db_call(poll_child, job, process, float('-inf'))
                    if maintenance:
                        await maintenance
                finally:
                    await self.pool.aclose()
