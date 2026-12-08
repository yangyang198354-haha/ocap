"""Resident async question worker, isolated ingestion/risk entry point."""
import asyncio
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--job-id', type=int, help='Internal isolated task execution')

    def handle(self, *args, **options):
        if options['job_id'] is not None and options['job_id'] <= 0:
            raise CommandError('job-id must be positive', returncode=2)
        if options['job_id']:
            from apps.cyber.jobs import execute_job
            execute_job(options['job_id'])
            return
        from apps.cyber.resident_worker import ResidentWorker
        asyncio.run(ResidentWorker().run(once=options['once']))
