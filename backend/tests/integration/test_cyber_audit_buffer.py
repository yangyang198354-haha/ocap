import copy
import os
import tempfile
import time
import uuid
from datetime import timedelta
from unittest.mock import patch

from django.db import OperationalError, transaction
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.utils import timezone

from apps.accounts.models import User
from apps.registry.models import RegistryUnit
from apps.residency.models import Membership
from apps.cyber.models import CyberQuestion,CyberJob,CyberTrace,CyberAuditCheckpoint
from apps.cyber.performance import ExecutionAudit
from apps.cyber.audit_buffer import ExecutionBuffer,apply_batch,recover_batches,spool_root,checkpoint_data


class AuditBufferTests(TransactionTestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        env=patch.dict(os.environ,{'CYBER_PRIVATE_ROOT':self.directory.name});env.start();self.addCleanup(env.stop)
        self.user=User.objects.create(account_no='audit-buffer',phone='13912345678')
        unit=RegistryUnit.objects.create(specific_part='audit-buffer')
        Membership.objects.create(user=self.user,unit=unit,role='OWNER',source='REGISTRY')
        self.q=CyberQuestion.objects.create(user=self.user,question='test',notice_version='test',
            client_request_id=uuid.uuid4(),state='RUNNING')
        self.job=CyberJob.objects.create(kind='QUESTION',object_id=str(self.q.pk),state='RUNNING',attempts=1,
            lease_until=timezone.now()+timedelta(minutes=5))
        self.audit=ExecutionAudit(attempt=1,queued_at=timezone.now())
        self.buffer=ExecutionBuffer(self.q.pk,1,self.audit)

    def row(self):
        return CyberTrace(question=self.q,stage='expert',tool='stage_duration',elapsed_ms=3)

    def save_with_charge(self, key):
        from apps.cyber.contracts import Budget, current_budget
        from apps.cyber.execution import save_orchestration
        metadata = dict(schema_version=1, engine='langgraph', graph_version='1.0.0',
                        profile_version='1.0.0', plan_digest='a'*64, state='RUNNING',
                        published=False, tasks=[], owner_attempt=1)
        budget = Budget(time.monotonic()+30, audit=self.audit)
        budget.event_buffer = self.buffer
        token = current_budget.set(budget)
        try:
            save_orchestration(self.q.pk, metadata, attempt=1, charge_key=key)
        finally:
            current_budget.reset(token)

    def test_plan_and_debit_have_one_commit_and_one_question_update(self):
        self.q.budget = {'tools': 3}
        self.q.save(update_fields=['budget'])
        self.events(1)
        with CaptureQueriesContext(connection) as queries:
            self.save_with_charge('tool_remaining')
        self.assertEqual(sum(q['sql'] == 'COMMIT' for q in queries), 1)
        self.assertEqual(sum(q['sql'].startswith('UPDATE "cyber_cyberquestion"') for q in queries), 1)
        self.q.refresh_from_db()
        self.assertEqual(self.q.budget['tool_remaining'], 2)
        self.assertEqual(self.q.orchestration['plan_digest'], 'a'*64)
        self.assertEqual(self.q.events.count(), 1)
        self.assertTrue(CyberAuditCheckpoint.objects.filter(question=self.q).exists())

    def test_checkpoint_failure_rolls_back_both_state_and_debit(self):
        self.events(1)
        with patch.object(CyberQuestion, 'save', side_effect=OperationalError('write interrupted')):
            with self.assertRaises(OperationalError):
                self.save_with_charge('llm_remaining')
        self.q.refresh_from_db()
        self.assertNotIn('llm_remaining', self.q.budget)
        self.assertFalse(self.q.orchestration)
        self.assertFalse(self.q.events.exists())
        self.assertFalse(CyberAuditCheckpoint.objects.filter(question=self.q).exists())

    def test_merged_checkpoint_rejects_exhaustion_and_lost_lease(self):
        self.q.budget = {'llm_remaining': 0}
        self.q.save(update_fields=['budget'])
        self.events(1)
        with self.assertRaisesMessage(ValueError, 'BUDGET_EXHAUSTED'):
            self.save_with_charge('llm_remaining')
        self.job.lease_until = timezone.now() - timedelta(seconds=1)
        self.job.save(update_fields=['lease_until'])
        with self.assertRaisesMessage(ValueError, 'CANCELLED'):
            self.save_with_charge('tool_remaining')
        self.q.refresh_from_db()
        self.assertEqual(self.q.budget, {'llm_remaining': 0})
        self.assertFalse(self.q.orchestration)
        self.assertFalse(self.q.events.exists())

    def test_reserve_then_charge_each_dispatch_with_its_checkpoint(self):
        from apps.cyber.contracts import Budget, current_budget
        from apps.cyber.performance import mark_request
        calls = []
        def dispatch():
            calls.append('dispatch')
            self.buffer.flush(checkpoint=True)
        budget = Budget(time.monotonic()+30, llm_remaining=2, audit=self.audit,
                        charge=calls.append, dispatch_charge=dispatch)
        budget.event_buffer = self.buffer
        token = current_budget.set(budget)
        try:
            for attempt in (1, 2):
                budget.consume('llm', provider_request=True)
                self.assertEqual(len(calls), attempt-1)
                with self.audit.operation('provider_request', kind='external_request', provider='LLM'):
                    mark_request('LLM', model='test')
                snapshot, _ = checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))
                self.assertEqual(snapshot['counters']['external_requests'], attempt)
            with self.assertRaisesMessage(ValueError, 'BUDGET_EXHAUSTED'):
                budget.consume('llm', provider_request=True)
            budget.consume('tool')
            self.assertEqual(calls, ['dispatch', 'dispatch', 'tool_remaining'])
        finally:
            current_budget.reset(token)

    def events(self,n=3):
        for i in range(n): self.buffer.process({'kind':'plan','stage':'plan','task_id':f't{i+1}',
            'expert':'public','skill':'public_info','status':'PENDING'})

    def test_batch_keeps_events_and_diagnostics_with_one_receipt(self):
        self.events();self.buffer.append(self.row())
        with CaptureQueriesContext(connection) as queries:self.buffer.flush()
        self.assertEqual(sum(q['sql'].startswith('INSERT INTO "cyber_cyberevent"') for q in queries),1)
        self.assertEqual(list(self.q.events.values_list('seq',flat=True)),[1,2,3])
        self.assertEqual(len(checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))[1]),4)
        self.assertFalse(self.q.traces.exists())
        self.assertEqual(len(CyberAuditCheckpoint.objects.get(question=self.q).batches),1)
        self.assertFalse(self.buffer.inflight);self.assertEqual(list(spool_root().glob('*.batch')),[])

    def test_compressed_checkpoint_preserves_full_sql_and_diagnostics(self):
        import json
        for index in range(400):
            self.audit.sql(f'SELECT col_{index} FROM cyber_document',many=False,seconds=.001,failed=False,vendor='sqlite')
        self.buffer.append(self.row())
        original=self.audit.snapshot()
        self.buffer.flush(checkpoint=True)
        checkpoint=CyberAuditCheckpoint.objects.get(question=self.q)
        snapshot,diagnostics=checkpoint_data(checkpoint)
        self.assertEqual(snapshot,original);self.assertEqual(len(diagnostics),1)
        self.assertLess(len(json.dumps(checkpoint.snapshot)),len(json.dumps(original))//2)
        checkpoint.snapshot['data']='invalid'
        with self.assertRaisesMessage(ValueError,'AUDIT_CHECKPOINT_INVALID'):checkpoint_data(checkpoint)

    def test_materialized_prefix_is_not_inserted_twice_or_rewritten(self):
        self.events();self.buffer.append(self.row());self.buffer.flush(materialize=True)
        self.assertEqual(self.q.traces.count(),4)
        self.buffer.flush(checkpoint=True)
        self.assertEqual(self.q.traces.count(),4)
        self.buffer.traces[0].elapsed_ms=99
        with self.assertRaisesMessage(ValueError,'AUDIT_BATCH_PREFIX_INVALID'):self.buffer.flush(checkpoint=True)

    def test_database_failure_retains_frozen_data_and_restart_recovers(self):
        self.events();self.buffer.append(self.row())
        with patch('apps.cyber.audit_buffer.apply_batch',side_effect=OperationalError('offline')) as write:
            with self.assertRaises(OperationalError): self.buffer.flush()
        self.assertEqual(write.call_count,3)
        self.assertEqual(len(self.buffer.inflight),1)
        self.assertEqual(len(list(spool_root().glob('*.batch'))),1)
        self.assertFalse(self.q.events.exists())
        self.assertEqual(recover_batches(),1)
        self.assertEqual(self.q.events.count(),3)
        self.assertEqual(len(checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))[1]),4)
        self.assertFalse(list(spool_root().glob('*.batch')))
        self.buffer.flush()  # Original caller may also retry after recovery.
        self.assertEqual(self.q.events.count(),3)
        self.assertEqual(len(checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))[1]),4)

    def test_outer_rollback_does_not_ack_or_discard_batch(self):
        self.events();self.buffer.append(self.row())
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.buffer.flush()
                self.assertTrue(self.buffer.inflight)
                raise RuntimeError('rollback')
        self.assertFalse(self.q.events.exists())
        self.assertTrue(self.buffer.inflight)
        self.buffer.flush()
        self.assertEqual(self.q.events.count(),3)
        self.assertFalse(self.buffer.inflight)

    def test_blocking_flush_does_not_wait_out_a_row_lock(self):
        from concurrent.futures import Future
        stuck=Future()
        self.buffer.pending=[stuck]
        self.buffer.DRAIN_TIMEOUT=.05
        self.events();self.buffer.append(self.row())
        with patch('apps.cyber.audit_buffer._in_transaction',return_value=True):
            started=time.monotonic()
            self.buffer.flush(checkpoint=True)
            self.assertLess(time.monotonic()-started,2)
        self.assertEqual(self.buffer.pending,[stuck])
        self.assertEqual(self.q.events.count(),3)

    def test_commit_confirmation_loss_is_idempotent(self):
        self.events();self.buffer.append(self.row())
        calls=[]
        def uncertain(body):
            apply_batch(body);calls.append(body['id'])
            if len(calls)==1: raise OperationalError('commit response lost')
        with patch('apps.cyber.audit_buffer.apply_batch',side_effect=uncertain): self.buffer.flush()
        self.assertEqual(len(calls),2);self.assertEqual(calls[0],calls[1])
        self.assertEqual(self.q.events.count(),3)
        self.assertEqual(len(checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))[1]),4)

    def test_failed_journal_keeps_pending_memory(self):
        self.buffer.append(self.row())
        with patch('apps.cyber.audit_buffer.journal',side_effect=OSError('disk full')):
            with self.assertRaises(OSError): self.buffer.flush()
        self.assertEqual(len(self.buffer.traces),1)
        self.buffer.flush(materialize=True);self.assertEqual(self.q.traces.count(),1)

    def test_id_collision_rejects_changed_body(self):
        self.buffer.append(self.row())
        with patch('apps.cyber.audit_buffer.apply_batch',side_effect=OperationalError('offline')):
            with self.assertRaises(OperationalError):self.buffer.flush()
        body=copy.deepcopy(next(iter(self.buffer.inflight.values())))
        apply_batch(body)
        body['traces'][0]['elapsed_ms']=9
        with self.assertRaisesMessage(ValueError,'AUDIT_BATCH_CONFLICT'):apply_batch(body)
        self.assertEqual(len(checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))[1]),1)

    def test_account_revoked_before_flush_blocks_public_events(self):
        self.events()
        User.objects.filter(pk=self.user.pk).update(status='DISABLED')
        self.buffer.flush()
        self.assertFalse(self.q.events.exists())
        self.assertEqual(len(checkpoint_data(CyberAuditCheckpoint.objects.get(question=self.q))[1]),3)

    def test_expired_lease_does_not_replay_public_state(self):
        self.events()
        CyberJob.objects.filter(pk=self.job.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        self.buffer.flush()
        self.assertFalse(self.q.events.exists())
        recover_batches()
        self.assertEqual(CyberAuditCheckpoint.objects.get(question=self.q).state,'INTERRUPTED')

    def test_deleted_question_is_not_resurrected_by_retry(self):
        self.buffer.append(self.row())
        with patch('apps.cyber.audit_buffer.apply_batch',side_effect=OperationalError('offline')):
            with self.assertRaises(OperationalError):self.buffer.flush()
        self.q.delete();recover_batches()
        self.assertFalse(CyberAuditCheckpoint.objects.exists());self.assertFalse(CyberTrace.objects.exists())
        self.assertFalse(list(spool_root().glob('*.batch')))

    def test_final_summary_write_failure_is_recovered_exactly_once(self):
        self.audit.finish('COMPLETE')
        self.buffer.append(CyberTrace(question=self.q,stage='all',tool='execution_audit',details=self.audit.snapshot()))
        with patch('apps.cyber.audit_buffer.apply_batch',side_effect=OperationalError('offline')):
            with self.assertRaises(OperationalError):self.buffer.flush(final=True)
        recover_batches();recover_batches()
        self.assertEqual(self.q.traces.filter(tool='execution_audit').count(),1)
        checkpoint=CyberAuditCheckpoint.objects.get(question=self.q)
        self.assertEqual(checkpoint.state,'FINAL');self.assertEqual(checkpoint.snapshot,{})

    def test_invalid_signature_is_visible_and_not_imported(self):
        self.buffer.append(self.row())
        with patch('apps.cyber.audit_buffer.apply_batch',side_effect=OperationalError('offline')):
            with self.assertRaises(OperationalError):self.buffer.flush()
        path=next(spool_root().glob('*.batch'));path.write_text('tampered')
        with self.assertLogs('apps.cyber.audit_buffer',level='ERROR') as logs:recover_batches()
        self.assertIn('AUDIT_BATCH_RECOVERY_INVALID',str(logs.output))
        self.assertFalse(self.q.traces.exists());self.assertTrue(path.exists())

    def test_async_transport_commits_checkpoint_before_sending_request(self):
        import subprocess,sys
        result=subprocess.run([sys.executable,'-m','tests.e2e.cyber_audit_async_runner'],capture_output=True,text=True,timeout=60)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('ASYNC_AUDIT_CHECKPOINT_BEFORE_HTTP_OK',result.stdout)
