"""python -m tests.e2e.cyber_fixture_server [--seed | --worker]."""
import os, sys
os.environ['DJANGO_SETTINGS_MODULE']='tests.e2e.cyber_fixture_settings'
import django
django.setup()
from django.core.management import call_command
if '--worker' in sys.argv:
    from tests.e2e.cyber_fixture_provider import record
    record('worker_started')
    call_command('run_cyber_worker')
elif '--seed' in sys.argv:
    import struct
    from django.utils import timezone
    from django.contrib.auth.hashers import make_password
    from apps.accounts.models import User, AdminAccount
    from apps.registry.models import RegistryUnit
    from apps.residency.models import Membership
    from apps.content.models import ContentPost
    from apps.cyber.models import CyberDocument,CyberChunk
    call_command('migrate',run_syncdb=True,verbosity=0)
    for index in range(3):
        user,_=User.objects.get_or_create(phone=f'1399000000{index}',defaults={'account_no':f'990000000{index}','nickname':f'fixture{index}'})
        if index<2:
            unit,_=RegistryUnit.objects.get_or_create(specific_part=f'fixture{index}', defaults={'building':'fixture','unit_no':str(index),'floor':'1','room':'1'})
            Membership.objects.get_or_create(user=user,unit=unit,defaults={'role':'RESIDENT','source':'REGISTRY'})
    admin,_=AdminAccount.objects.get_or_create(username='cyberfixture',defaults={'password':make_password('Fixture12345')})
    for title,status in [('道路维修安排','PUBLISHED'),('电梯维护安排','PUBLISHED'),('尚未发布的安排','DRAFT')]:
        ContentPost.objects.get_or_create(title=title,defaults={'status':status,'published_at':timezone.now(),'created_by_admin_id':admin.pk,'doc':{'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':title+'，请核查安排。'}]}]}})
    for kind in ['CASE','LAW']:
        doc,_=CyberDocument.objects.get_or_create(title=f'历史{kind}材料',defaults={'kind':kind,'active':True,'state':'READY'})
        CyberChunk.objects.get_or_create(document=doc,revision=1,chunk_no=0,defaults={'text':'历史案件：2026年12月1日提交材料，尚未判决。','locator':'第1页','embedding':struct.pack('<ff',1.,0.),'dimension':2,'model_fingerprint':'browser-fixture'})
    print('SEEDED A=13990000000 B=13990000001 ineligible=13990000002 admin=cyberfixture')
else:
    call_command('runserver','127.0.0.1:18765',use_reloader=False)
