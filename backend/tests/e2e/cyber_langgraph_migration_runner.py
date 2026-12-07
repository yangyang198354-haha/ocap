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
Q=apps.get_model('cyber','CyberQuestion');assert Q.objects.get(pk=q.pk).orchestration=={}
Q.objects.filter(pk=q.pk).update(orchestration={'engine':'langgraph'})
apps=migrate('0004_orchestration_sessions')
assert 'orchestration' not in {f.name for f in apps.get_model('cyber','CyberQuestion')._meta.fields}
apps=migrate('0005_langgraph_orchestration')
Q=apps.get_model('cyber','CyberQuestion');assert Q.objects.get(pk=q.pk).orchestration=={}
Q.objects.filter(pk=q.pk).delete();assert not Q.objects.filter(pk=q.pk).exists()
print('0004 -> 0005 -> 0004 -> 0005 OK; legacy default and metadata lifecycle OK')
