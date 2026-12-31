"""Isolated real migration graph forward/backward execution, never production DB."""
import os,uuid
os.environ['DJANGO_SETTINGS_MODULE']='config.test_settings'
import django
django.setup()
from django.conf import settings
settings.MIGRATION_MODULES={}
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
executor=MigrationExecutor(connection)
leaves=executor.loader.graph.leaf_nodes()
old=[('accounts','0005_authtoken_remember_kind')]
executor.migrate(old)
LegacyUser=executor.loader.project_state(old).apps.get_model('accounts','User')
for i in range(2):
    LegacyUser.objects.create(account_no=str(1000000000+i))
from django.utils import timezone
LegacyToken=executor.loader.project_state(old).apps.get_model('accounts','AuthToken')
legacy=LegacyUser.objects.get(account_no="1000000000")
for index in range(2):
    session=LegacyToken.objects.create(user_id=legacy.pk, principal="MEMBER", key_hash=str(index), last_active_at=timezone.now())
last_activity=timezone.now()
LegacyToken.objects.filter(pk=session.pk).update(last_active_at=last_activity)
executor=MigrationExecutor(connection)
executor.migrate([(app,name) for app,name in leaves if app!='cyber']+[('cyber','0003_chat_provider_deepseek_key')])
state=executor.loader.project_state([(app,name) for app,name in leaves if app!='cyber']+[('cyber','0003_chat_provider_deepseek_key')])
User=state.apps.get_model('accounts','User'); Question=state.apps.get_model('cyber','CyberQuestion')
ids=set(User.objects.filter(account_no__in=['1000000000','1000000001']).values_list('maple_id',flat=True))
assert len(ids)==2 and all(v.startswith('hf_') and len(v)==9 for v in ids)
migrated=User.objects.get(pk=legacy.pk)
assert migrated.login_count==2 and not hasattr(migrated, 'login_history_partial')
assert migrated.last_login_at==session.created_at and migrated.last_active_at==last_activity
empty=User.objects.get(account_no='1000000001')
assert empty.login_count==0 and empty.last_login_at is None
assert not state.apps.get_model('accounts','LoginEvent').objects.exists()
u=User.objects.create(account_no='migration440',phone='13999994400')
qs=[Question.objects.create(user_id=u.pk,question='legacy',notice_version='test',client_request_id=uuid.uuid4()) for _ in range(2)]
executor=MigrationExecutor(connection);executor.migrate([('cyber','0004_orchestration_sessions')])
state=executor.loader.project_state([('cyber','0004_orchestration_sessions')])
rows=list(state.apps.get_model('cyber','CyberQuestion').objects.filter(pk__in=[q.pk for q in qs]))
assert len({r.session_id for r in rows})==2
executor=MigrationExecutor(connection);executor.migrate([('cyber','0003_chat_provider_deepseek_key')])
assert 'cyber_cybersession' not in connection.introspection.table_names()
executor=MigrationExecutor(connection);executor.migrate([('cyber','0004_orchestration_sessions')])
print('0003 -> 0004 -> 0003 -> 0004 OK; independent legacy session backfill OK')
