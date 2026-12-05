"""MOD-404 / IFC-416: independent serial worker with hard child deadlines."""
import subprocess
import sys
import time

from django.core.management.base import BaseCommand
from django.db import connections

from apps.cyber.jobs import claim_job
from apps.cyber.models import CyberDocument, CyberJob, CyberQuestion


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--job-id", type=int, help="Internal isolated task execution")

    def handle(self, *args, **options):
        if options["job_id"]:
            from apps.cyber.jobs import execute_job
            execute_job(options["job_id"])
            return
        while True:
            job = claim_job()
            if job:
                connections.close_all()
                try:
                    process = subprocess.Popen([sys.executable, "manage.py", "run_cyber_worker", "--job-id", str(job.pk),
                                    "--settings=" + __import__("os").environ["DJANGO_SETTINGS_MODULE"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    deadline = time.monotonic() + (300 if job.kind == "INGEST" else 90)
                    try:
                        while process.poll() is None:
                            cancelled = job.kind == "QUESTION" and not CyberQuestion.objects.filter(pk=job.object_id, state__in=["QUEUED", "RUNNING", "COMPLETE"]).exists()
                            if cancelled or time.monotonic() >= deadline:
                                process.terminate()
                                try:
                                    process.wait(timeout=2)
                                except subprocess.TimeoutExpired:
                                    process.kill()
                                    process.wait()
                                if cancelled:
                                    break
                                raise subprocess.TimeoutExpired(process.args, 90)
                            time.sleep(0.2)
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait()
                except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
                    CyberJob.objects.filter(pk=job.pk, state="RUNNING", attempts=job.attempts).update(state="FAILED", error_code="TASK_TIMEOUT")
                    if job.kind == "INGEST":
                        CyberDocument.objects.filter(pk=job.object_id, revision=job.revision, state="QUEUED").update(state="FAILED", error_code="TASK_TIMEOUT", active=False)
                    elif job.kind == "QUESTION":
                        CyberQuestion.objects.filter(pk=job.object_id, state__in=["QUEUED", "RUNNING"]).update(state="FAILED")
            if options["once"]:
                return
            if not job:
                time.sleep(1)
