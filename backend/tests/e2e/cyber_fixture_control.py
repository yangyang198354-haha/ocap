"""Fixture-only CLI: --empty / --restore / --revoke; never exposed as HTTP."""
import os,sys
os.environ['DJANGO_SETTINGS_MODULE']='tests.e2e.cyber_fixture_settings'
import django
django.setup()
from apps.cyber.models import CyberDocument
from apps.content.models import ContentPost
from tests.e2e.cyber_fixture_provider import record
if '--empty' in sys.argv:
    CyberDocument.objects.update(active=False); record('control_empty')
elif '--restore' in sys.argv:
    CyberDocument.objects.filter(state='READY').update(active=True); record('control_restore')
elif '--revoke' in sys.argv:
    CyberDocument.objects.update(active=False)
    ContentPost.objects.filter(title__in=['道路维修安排','电梯维护安排']).update(status='DRAFT')
    record('control_revoke')
else:
    raise SystemExit('Specify --empty, --restore, or --revoke')
