"""Real async transport/DB bridge on an isolated file database (no network)."""
import asyncio
import os
import tempfile
import time
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock,patch

os.environ['DJANGO_SETTINGS_MODULE']='config.test_settings'
from django.conf import settings
directory=tempfile.TemporaryDirectory()
settings.DATABASES['default']['NAME']=str(Path(directory.name)/'async-audit.sqlite3')
os.environ['CYBER_PRIVATE_ROOT']=directory.name
import django
django.setup()
from django.core.management import call_command
from django.db import connections
from django.utils import timezone
call_command('migrate',run_syncdb=True,verbosity=0)
from apps.accounts.models import User
from apps.registry.models import RegistryUnit
from apps.residency.models import Membership
from apps.cyber.models import CyberQuestion,CyberJob,CyberAuditCheckpoint
from apps.cyber.performance import ExecutionAudit
from apps.cyber.audit_buffer import ExecutionBuffer,checkpoint_data
from apps.cyber.async_provider import ProviderPool,frames
from apps.cyber.contracts import Budget,current_budget
from apps.cyber.runtime import db_call
import httpx

user=User.objects.create(account_no='async-audit',phone='13912345678')
Membership.objects.create(user=user,unit=RegistryUnit.objects.create(specific_part='async-audit'),role='OWNER',source='REGISTRY')
question=CyberQuestion.objects.create(user=user,question='test',notice_version='test',client_request_id=uuid.uuid4(),state='RUNNING')
CyberJob.objects.create(kind='QUESTION',object_id=str(question.pk),state='RUNNING',attempts=1,lease_until=timezone.now()+timedelta(minutes=1))
audit=ExecutionAudit(attempt=1,queued_at=timezone.now())
buffer=ExecutionBuffer(question.pk,1,audit)

async def run():
    seen=[]
    async def transport(request):
        checkpoint=await db_call(CyberAuditCheckpoint.objects.get,question=question)
        snapshot,_=checkpoint_data(checkpoint)
        assert snapshot['counters']['external_requests']==1
        assert snapshot['operations'][0]['dispatched']
        seen.append(True)
        return httpx.Response(200,json={'result':'ok'})
    pool=ProviderPool(httpx.MockTransport(transport))
    budget=Budget(time.monotonic()+15,audit=audit);budget.event_buffer=buffer
    token=current_budget.set(budget)
    try:
        with patch.object(asyncio.get_running_loop(),'getaddrinfo',new=AsyncMock(return_value=[(2,1,6,'',('8.8.8.8',443))])):
            with audit.operation('provider_request',kind='external_request',provider='LLM',dispatched=False):
                result=[frame async for frame in frames(pool,{'base_url':'https://example.test/v1','model':'test','api_key':'test'},
                    {'example.test'},'/chat/completions',{},deadline=time.monotonic()+10)]
        assert seen and result[-1]==('json',{'result':'ok'})
    finally:
        await pool.aclose();current_budget.reset(token)

try:
    asyncio.run(run())
    assert audit.sql_count>0
    print('ASYNC_AUDIT_CHECKPOINT_BEFORE_HTTP_OK')
finally:
    connections.close_all()
    directory.cleanup()
