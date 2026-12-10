"""Real 0004/0005 migration roundtrip on isolated in-memory database."""
import os, uuid
os.environ['DJANGO_SETTINGS_MODULE']='config.test_settings'
import django
django.setup()
from django.conf import settings
settings.MIGRATION_MODULES={}
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
executor=MigrationExecutor(connection)
leaves=executor.loader.graph.leaf_nodes()
targets=[(app,name) for app,name in leaves if app!='cyber']+[('cyber','0004_orchestration_sessions')]
executor.migrate(targets)
apps=executor.loader.project_state(targets).apps
u=apps.get_model('accounts','User').objects.create(account_no='lg-migration',phone='13999994700')
q=apps.get_model('cyber','CyberQuestion').objects.create(user_id=u.pk,question='legacy',notice_version='test',client_request_id=uuid.uuid4())
def migrate(name):
    ex=MigrationExecutor(connection);ex.migrate([('cyber',name)])
    return ex.loader.project_state([('cyber',name)]).apps
apps=migrate('0005_langgraph_orchestration')
T=apps.get_model('cyber','CyberTrace');t=T.objects.create(question_id=q.pk,stage='review')
apps=migrate('0006_trace_details');T=apps.get_model('cyber','CyberTrace');assert T.objects.get(pk=t.pk).details=={}
T.objects.filter(pk=t.pk).update(details={'version':1})
apps=migrate('0005_langgraph_orchestration');assert 'details' not in {f.name for f in apps.get_model('cyber','CyberTrace')._meta.fields}
apps=migrate('0006_trace_details');assert apps.get_model('cyber','CyberTrace').objects.get(pk=t.pk).details=={}
apps=migrate('0007_audit_checkpoint')
C=apps.get_model('cyber','CyberAuditCheckpoint')
C.objects.create(question_id=q.pk,attempt=1,batches={'test':'hash'},snapshot={'version':2})
from django.db import transaction,IntegrityError
try:
    with transaction.atomic(): C.objects.create(question_id=q.pk,attempt=1)
except IntegrityError: pass
else: raise AssertionError('AUDIT_ATTEMPT_NOT_UNIQUE')
apps=migrate('0006_trace_details');assert apps.get_model('cyber','CyberTrace').objects.filter(pk=t.pk).exists()
apps=migrate('0007_audit_checkpoint')
apps.get_model('cyber','CyberAuditCheckpoint').objects.create(question_id=q.pk,attempt=1)
apps.get_model('cyber','CyberQuestion').objects.filter(pk=q.pk).delete();assert not apps.get_model('cyber','CyberTrace').objects.filter(pk=t.pk).exists()
assert not apps.get_model('cyber','CyberAuditCheckpoint').objects.exists()
print('0005 -> 0006 -> 0005 -> 0006 OK')
print('0006 -> 0007 -> 0006 -> 0007 audit uniqueness/cascade OK')
