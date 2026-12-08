"""MOD-404 / IFC-416: independent serial worker with hard child deadlines."""
import subprocess
import sys
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from apps.cyber.jobs import claim_job
from apps.cyber.models import CyberDocument, CyberJob, CyberQuestion


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--job-id", type=int, help="Internal isolated task execution")

    def handle(self, *args, **options):
        if options['job_id'] is not None and options['job_id'] <= 0:
            raise CommandError('job-id must be positive', returncode=2)
        if options["job_id"]:
            from apps.cyber.jobs import execute_job
            execute_job(options["job_id"])
            return
        active = {}
        last_cleanup = 0
        while True:
            from apps.cyber.observation_logs import flush_diagnostics
            flush_diagnostics()
            if time.monotonic() - last_cleanup >= 60:
                from django.core.management import call_command
                call_command('cleanup_cyber', batch_size=100, verbosity=0)
                last_cleanup = time.monotonic()
            for kind in ('QUESTION', 'INGEST', 'RISK'):
                if kind in active:
                    continue
                job = claim_job(kind)
                if not job:
                    continue
                connections.close_all()
                process = subprocess.Popen([sys.executable, "manage.py", "run_cyber_worker", "--job-id", str(job.pk),
                                    "--settings=" + __import__("os").environ["DJANGO_SETTINGS_MODULE"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                seconds = 300 if kind == 'INGEST' else 30 if kind == 'RISK' else 90
                if kind == 'QUESTION':
                    from django.utils import timezone
                    question = CyberQuestion.objects.get(pk=job.object_id)
                    if question.deadline_at:
                        seconds = max(0, (question.deadline_at - timezone.now()).total_seconds())
                active[kind] = (job, process, time.monotonic() + seconds)
            for kind, (job, process, deadline) in list(active.items()):
                cancelled = kind == 'QUESTION' and not CyberQuestion.objects.filter(pk=job.object_id, state__in=['QUEUED', 'RUNNING', 'COMPLETE']).exists()
                expired = time.monotonic() >= deadline
                if process.poll() is None and (cancelled or expired):
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                if process.poll() is None:
                    continue
                if cancelled:
                    from apps.cyber.orchestrator import terminal
                    terminal(job.object_id, 'CANCELLED')
                if expired or process.returncode:
                    changed = CyberJob.objects.filter(pk=job.pk, state="RUNNING", attempts=job.attempts).update(state="FAILED", error_code="TASK_TIMEOUT")
                    if job.kind == "INGEST":
                        CyberDocument.objects.filter(pk=job.object_id, revision=job.revision, state="QUEUED").update(state="FAILED", error_code="TASK_TIMEOUT", active=False)
                    elif job.kind == "QUESTION" and changed:
                        from apps.cyber.orchestrator import terminal
                        terminal(job.object_id, 'CANCELLED' if cancelled else 'DEADLINE_EXCEEDED' if expired else 'PROVIDER_UNAVAILABLE')
                del active[kind]
            if options["once"] and not active:
                return
            time.sleep(.2)
