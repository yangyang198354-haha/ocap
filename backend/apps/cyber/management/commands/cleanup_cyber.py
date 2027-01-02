"""MOD-404: bounded audit deletion, including strict early-delete UUID."""
import uuid
import os
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.conf import settings

from apps.cyber.models import CyberDocument, CyberJob, CyberQuestion, CyberSession


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=100)
        parser.add_argument("--question-id", type=uuid.UUID)

    def handle(self, *args, **options):
        size = options["batch_size"]
        if not 1 <= size <= 1000:
            raise CommandError("batch-size must be 1..1000", returncode=2)
        rows = CyberQuestion.all_objects.all()
        rows = rows.filter(pk=options["question_id"]) if options["question_id"] else rows.filter(expires_at__lte=timezone.now())
        ids = list(rows.values_list("pk", flat=True)[:size])
        CyberJob.objects.filter(kind__in=["QUESTION", "RISK"], object_id__in=[str(pk) for pk in ids]).delete()
        CyberQuestion.all_objects.filter(pk__in=ids).delete()
        empty = list(CyberSession.objects.filter(cyberquestion__isnull=True, created_at__lte=timezone.now() - timedelta(days=180)).values_list('pk', flat=True)[:size])
        CyberSession.objects.filter(pk__in=empty).delete()
        root = Path(os.environ.get("CYBER_PRIVATE_ROOT", str(settings.BASE_DIR / "var" / "cyber-private"))).resolve()
        removed = 0
        for document in CyberDocument.objects.filter(state="DELETE_PENDING").order_by("pk")[:size]:
            try:
                from apps.cyber.kb_admin import delete_history
                target = Path(document.private_path).resolve() if document.private_path else None
                if target is not None:
                    if not target.is_relative_to(root) or target == root:
                        continue
                    target.unlink(missing_ok=True)
                delete_history(document.pk)
                CyberDocument.objects.filter(pk=document.pk, revision=document.revision, state="DELETE_PENDING").update(state="DELETED", private_path="", active=False)
                removed += 1
            except OSError:
                continue
        self.stdout.write(f"Deleted sessions: {len(ids)}")
        self.stdout.write(f"Deleted pending files: {removed}")
