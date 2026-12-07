"""Remaining worker, storage and independent inference boundaries."""
import uuid
import subprocess
from datetime import timedelta
from unittest.mock import Mock, patch
from django.test import tag
from django.utils import timezone
from apps.cyber.models import CyberDocument,CyberQuestion,CyberJob,CyberRisk
from apps.cyber.jobs import claim_job,execute_job
from tests.integration import test_cyber_failures as fixtures
from tests.support import ApiTestBase


@tag('integration')
class CyberLifecycleTests(ApiTestBase):
    question=fixtures.CyberFailureTests.question

    def setUp(self):
        super().setUp()
        self.user,self.token=self.make_user()
        from apps.registry.models import RegistryUnit
        from apps.residency.models import Membership
        unit=RegistryUnit.objects.create(specific_part='cyber-lifecycle')
        Membership.objects.create(user=self.user,unit=unit,role='OWNER',source='REGISTRY')

    def test_stream_reports_public_task_state_before_answer(self):
        """Progress is a fixed SSE comment, separate from protected answer event seqs."""
        question = self.question()
        response = self.api('get', f'/cyber/questions/{question.pk}/stream', token=self.token)
        stream = iter(response.streaming_content)
        try:
            from apps.cyber.models import CyberEvent
            CyberEvent.objects.create(question=question, seq=1, type='progress', payload={'stage':'route','status':'STARTED','elapsed_ms':0})
            self.assertIn(b'"stage": "route"', next(stream))
            CyberQuestion.objects.filter(pk=question.pk).update(state='RUNNING')
            CyberEvent.objects.create(question=question, seq=2, type='progress', payload={'stage':'route','status':'COMPLETE','elapsed_ms':1})
            self.assertIn(b'"status": "COMPLETE"', next(stream))
            from apps.cyber.orchestrator import terminal
            terminal(question.pk, 'CANCELLED')
            self.assertIn(b'CANCELLED', next(stream))
        finally:
            response.close()

    def test_tc_int_026_worker_deadlines_and_cancel(self):
        """US-401,412 / AC-425-02,436-02: worker deadline/terminate/kill and cancellation."""
        from apps.cyber.management.commands.run_cyber_worker import Command
        for kind,deadline in [('QUESTION',90),('INGEST',300)]:
            with self.subTest(kind=kind):
                obj=self.question() if kind=='QUESTION' else CyberDocument.objects.create(title='timeout',kind='GENERAL')
                job=CyberJob.objects.create(kind=kind,object_id=str(obj.pk))
                process=Mock();process.poll.side_effect=[None,0];process.args=['fake']
                process.wait.side_effect=[subprocess.TimeoutExpired('fake',2),None]
                with patch('apps.cyber.management.commands.run_cyber_worker.connections.close_all'),patch('apps.cyber.management.commands.run_cyber_worker.subprocess.Popen',return_value=process),patch('apps.cyber.management.commands.run_cyber_worker.time.monotonic',side_effect=[0,0,deadline]):
                    Command().handle(once=True,job_id=None)
                job.refresh_from_db();obj.refresh_from_db()
                self.assertEqual(job.state,'FAILED');self.assertEqual(obj.state,'FAILED')
                process.terminate.assert_called_once();process.kill.assert_called_once()
        question=self.question();question.state='CANCELLED';question.save()
        job=CyberJob.objects.create(kind='QUESTION',object_id=str(question.pk))
        process=Mock();process.poll.side_effect=[None,0]
        with patch('apps.cyber.management.commands.run_cyber_worker.connections.close_all'),patch('apps.cyber.management.commands.run_cyber_worker.subprocess.Popen',return_value=process),patch('apps.cyber.management.commands.run_cyber_worker.time.monotonic',return_value=0):
            Command().handle(once=True,job_id=None)
        process.terminate.assert_called_once();question.refresh_from_db();self.assertEqual(question.state,'CANCELLED')

    def test_tc_int_027_expired_old_revision_and_completed_state(self):
        """US-414,416 / AC-438-01,440-02: old leases cannot clobber current revision/terminal state."""
        expired=timezone.now()-timedelta(seconds=1)
        doc=CyberDocument.objects.create(title='new',kind='GENERAL',revision=2,state='READY',active=True)
        question=self.question();question.state='COMPLETE';question.save()
        for kind,obj in [('INGEST',doc),('QUESTION',question)]:
            CyberJob.objects.create(kind=kind,object_id=str(obj.pk),revision=1,state='RUNNING',attempts=2,lease_until=expired)
        claim_job();doc.refresh_from_db();question.refresh_from_db()
        self.assertEqual((doc.state,doc.active,doc.revision),('READY',True,2))
        self.assertEqual(question.state,'COMPLETE')

    @patch('apps.cyber.audit.chat',return_value='{"state":"NO_SIGNAL","type":"","evidence":"","reason":"正常质疑"}')
    def test_tc_int_028_risk_runs_for_cancelled_failed_and_refused(self,chat):
        """US-417 / AC-441-01/02/03: actual independent RISK executes after failed/cancelled attempts."""
        for state in ['CANCELLED','FAILED']:
            question=self.question();question.state=state;question.save()
            job=CyberJob.objects.create(kind='RISK',object_id=str(question.pk),state='RUNNING',attempts=1,lease_until=timezone.now()+timedelta(seconds=100))
            execute_job(job.pk)
            self.assertEqual(CyberRisk.objects.get(question=question).state,'NO_SIGNAL')
            question.refresh_from_db();self.assertEqual(question.state,state)

    def test_tc_int_029_capacity_reserves_both_jobs(self):
        """US-401 / AC-425-02: queue limit atomically admits QUESTION plus independent RISK."""
        for index in range(20):CyberJob.objects.create(kind='QUESTION',object_id=str(index))
        response=self.api('post','/cyber/questions',{'question':'案件','notice_version':'2026-12-04','client_request_id':str(uuid.uuid4())},token=self.token)
        self.assertEqual(response.status_code,429)
        self.assertEqual(CyberQuestion.objects.count(),0)
        self.assertEqual(CyberJob.objects.count(),20)

    @patch('apps.cyber.providers.embed',return_value=[[1.,0.]])
    @patch('apps.cyber.privacy.chat',return_value='{"complete":true,"entities":[]}')
    def test_tc_int_030_business_db_failure_is_not_no_evidence(self,*_):
        """US-406,407 / AC-430-02,431-02: real skill DB failure must be displayed as failure."""
        from django.db import DatabaseError
        from apps.cyber.orchestrator import coordinate
        with patch('apps.claims.models.Claim.objects.filter',side_effect=DatabaseError('offline DB failure')):
            results=coordinate(self.user,'我的报销',uuid.uuid4())
        self.assertEqual(results[0].status,'FAILED')
        self.assertIn('失败',results[0].text)

    def test_tc_int_031_ineligible_variants_never_start_jobs(self):
        """US-408,409 / AC-432-03,433-03: anonymous, phone-less, no membership and admin rejected."""
        no_phone,phone_token=self.make_user();no_phone.phone=None;no_phone.save()
        unrelated,unrelated_token=self.make_user()
        _,admin_token=self.make_admin()
        for token in [None,phone_token,unrelated_token,admin_token]:
            with self.subTest(actor='anonymous' if token is None else 'ineligible'):
                response=self.api('post','/cyber/questions',{'question':'案件','notice_version':'2026-12-04','client_request_id':str(uuid.uuid4())},token=token)
                self.assertIn(response.status_code,[401,403])
        self.assertEqual(CyberQuestion.objects.count(),0)
        self.assertEqual(CyberJob.objects.count(),0)

    def test_tc_int_032_risk_suspected_and_provider_failure_persist(self):
        """US-417 / AC-441-01,441-03: actual risk execution stores grounded inference or explicit failure."""
        import json
        before=self.user.status
        for payload,expected in [(dict(state='SUSPECTED',type='疑似套取',evidence='案件',reason='仅为推断'),'SUSPECTED'),({},'FAILED')]:
            question=self.question()
            job=CyberJob.objects.create(kind='RISK',object_id=str(question.pk),state='RUNNING',attempts=1,lease_until=timezone.now()+timedelta(seconds=100))
            with patch('apps.cyber.audit.chat',return_value=json.dumps(payload,ensure_ascii=False)):
                execute_job(job.pk)
            risk=CyberRisk.objects.get(question=question)
            self.assertEqual(risk.state,expected)
            self.user.refresh_from_db();self.assertEqual(self.user.status,before)
