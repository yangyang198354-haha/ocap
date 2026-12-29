"""US445-454: real API, Job, graph, process storage and private log export."""
import json,uuid
from datetime import timedelta
from unittest.mock import patch
from django.test import tag
from django.utils import timezone
from apps.cyber import providers
from apps.cyber.models import CyberQuestion,CyberJob,CyberTrace,CyberEvent,CyberRisk
from apps.cyber.observability import emit_process,record_diagnostic,public_process
from tests.e2e import test_cyber_journeys as helpers

@tag('integration')
class ObservabilityIntegrationTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None

    def test_audit_list_returns_summary_and_detail_returns_full_record(self):
        """列表只回摘要，详情保留完整事件流，避免整页响应过大导致前端超时。"""
        question=CyberQuestion.objects.create(user=self.user,question='审计摘要测试',notice_version='2026-12-04',
            client_request_id=uuid.uuid4(),state='COMPLETE')
        CyberEvent.objects.create(question=question,seq=1,type='delta',payload={'text':'答案片段'},emitted_at=timezone.now())
        CyberRisk.objects.create(question=question,state='NO_SIGNAL')

        listing=self.api('get','/admin/cyber/audits',token=self.admin_token)
        self.assertEqual(listing.status_code,200)
        row=next(item for item in listing.data['results'] if item['id']==str(question.pk))
        self.assertEqual(row['question'],'审计摘要测试')
        self.assertEqual(row['risk']['state'],'NO_SIGNAL')
        for field in ('sent_events','trace','orchestration','execution_audits','audit_persistence','process'):
            self.assertNotIn(field,row)

        detail=self.api('get',f'/admin/cyber/audits/{question.pk}',token=self.admin_token)
        self.assertEqual(detail.status_code,200)
        record=detail.data['results'][0]
        self.assertEqual(record['sent_events'][0]['payload']['text'],'答案片段')
        self.assertIn('trace',record)
        self.assertIn('orchestration',record)

    def test_tc_int_487_identity_complete_publish_and_audit(self):
        """US446/447/449/451/454 AC472-01,473-01,475-01,477-01,480-01."""
        original=providers.chat
        def privacy(messages):
            if '识别全部个人' in messages[0]['content']:
                text=messages[1]['content'];return json.dumps({'complete':True,'entities':[x for x in ('赛博','赛博红枫') if x in text]})
            return original(messages)
        with patch('apps.cyber.privacy.chat',side_effect=privacy):
            q=self.ask('你是谁');events=self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual((q.state,q.outcome),('COMPLETE','ANSWERED'))
        self.assertIn('我是赛博',''.join(e['data'].get('text','') for e in events))
        process=[e for e in events if e['type']=='process'];self.assertTrue(process)
        self.assertEqual(process[-1]['data']['kind'],'terminal')
        self.assertLess(next(i for i,e in enumerate(events) if e['type']=='process'),next(i for i,e in enumerate(events) if e['type']=='delta'))
        response=self.api('get',f'/admin/cyber/audits/{q.pk}',token=self.admin_token)
        self.assertEqual(response.status_code,200);self.assertEqual(response.data['results'][0]['diagnostic_id'],str(q.pk))
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{q.pk}',token=self.token).status_code,403)

    def test_tc_int_488_business_query_tools_and_log(self):
        """US445/448/452/453 AC471-01,474-01,478-01,479-01."""
        from apps.content.models import ContentPost
        ContentPost.objects.create(title='中房退场公告',status='PUBLISHED',published_at=timezone.now(),created_by_admin_id=self.admin.pk,doc={'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':'中房于2026年12月退出。'}]}]})
        original=providers.chat
        def model(messages):
            if messages[0]['content'].startswith('只输出JSON'):return json.dumps({'actions':[{'action':'search','domain':'public_info','query':'中房'}]})
            return original(messages)
        with patch.object(providers,'chat',side_effect=model):q=self.ask('中房什么时候退场');events=self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.outcome,'ANSWERED')
        tools=[e.payload for e in q.events.filter(type='process') if e.payload.get('kind')=='tool' and e.payload.get('skill')=='public_info']
        self.assertEqual([e['status'] for e in tools],['RUNNING','COMPLETE'])
        self.assertTrue(all(e.get('task_id')=='t1' for e in tools))
        from apps.cyber.observation_logs import export_diagnostics
        export_diagnostics(after_id=0)
        from pathlib import Path
        logs=''.join(p.read_text() for p in Path(self.directory.name,'observability').glob('*.ndjson'))
        self.assertIn(str(q.pk),logs);self.assertNotIn('中房什么时候退场',logs);self.assertNotIn('2026年12月退出',logs)

    def test_tc_int_489_route_failure_has_specific_diagnostics(self):
        """US445/453 AC471-02,479-01/02."""
        with patch.object(providers,'chat',return_value='INVALID_PRIVATE_MARKER'),patch('apps.cyber.routing._intent_plan',return_value=None):
            q=self.ask('中房什么时候退场');events=self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'FAILED')
        self.assertEqual(events[-1]['data']['code'],'ROUTE_UNRESOLVED')
        self.assertFalse(q.events.filter(type='delta').exists())
        self.assertIn('ROUTE_FORMAT_INVALID',list(q.traces.values_list('error_code',flat=True)))
        self.assertNotIn('INVALID_PRIVATE_MARKER',str(list(q.traces.values('details'))))
        self.assertEqual(CyberJob.objects.get(kind='QUESTION',object_id=str(q.pk)).error_code,'ROUTE_UNRESOLVED')

    def test_tc_int_490_review_failure_retains_completed_task(self):
        """US449/451 AC475-01/477-01."""
        original=providers.chat
        def privacy(messages):
            if '识别全部个人' in messages[0]['content']:
                return '{"complete":true,"entities":[]}'
            if '审查不可信候选' in messages[0]['content']:
                return '{"safe":false}'
            return original(messages)
        with patch('apps.cyber.privacy.chat',side_effect=privacy),patch('apps.cyber.privacy.requires_legal_review',return_value=True):q=self.ask('你是谁');events=self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'FAILED')
        self.assertEqual(events[-1]['data']['code'],'OUTPUT_REVIEW_FAILED')  # No rejection quote is not a valid verdict.
        # 增量先于复核下发，复核失败时不得出现 done，已下发内容由 error 覆盖。
        self.assertFalse(q.events.filter(type='done').exists())
        self.assertTrue(q.events.filter(type='process',payload__kind='task',payload__status='COMPLETE').exists())
        self.assertEqual(events[-1]['data']['diagnostic_id'],str(q.pk))

    def running(self):
        q=self.ask('测试观测');q.state='RUNNING';q.save(update_fields=['state'])
        j=CyberJob.objects.get(kind='QUESTION',object_id=str(q.pk));j.state='RUNNING';j.attempts=1;j.lease_until=timezone.now()+timedelta(seconds=60);j.save()
        return q,j

    def test_tc_int_491_limits_reserve_terminal_and_fence(self):
        """US450/452 NFUNC105 AC476-02,478-02,481-03."""
        q,j=self.running()
        for _ in range(130):emit_process(q.pk,attempt=1,event={'kind':'stage','stage':'route','status':'RUNNING'})
        emit_process(q.pk,attempt=1,event={'kind':'terminal','stage':'review','status':'FAILED'})
        self.assertEqual(q.events.filter(type='process').count(),128)
        self.assertTrue(q.events.filter(type='process').last().payload['truncated'])
        count=q.events.count();j.lease_until=timezone.now()-timedelta(seconds=1);j.save()
        self.assertIsNone(emit_process(q.pk,attempt=1,event={'kind':'stage','stage':'route','status':'RUNNING'}));self.assertEqual(q.events.count(),count)
        self.assertLessEqual(q.traces.exclude(details={}).count(),256)

    def test_tc_int_492_terminal_event_closes_unfinished_tasks(self):
        """US449/450 AC475-01,476-02: cancelled terminal cannot leave task RUNNING."""
        q,j=self.running()
        emit_process(q.pk,attempt=1,event={'kind':'task','stage':'expert','task_id':'t1','expert':'case','skill':'case_knowledge','status':'RUNNING'})
        from apps.cyber.orchestrator import terminal
        terminal(q.pk,'CANCELLED',attempt=1,stage='expert')
        q.refresh_from_db();self.assertEqual(q.state,'CANCELLED')
        latest={e.payload['task_id']:e.payload['status'] for e in q.events.filter(type='process') if e.payload.get('kind')=='task'}
        self.assertNotEqual(latest['t1'],'RUNNING')

    def test_tc_int_493_old_and_expired_snapshot(self):
        """US454 AC480-01/02."""
        q=self.ask('旧历史');self.assertFalse(public_process(q)['available'])
        CyberQuestion.all_objects.filter(pk=q.pk).update(expires_at=timezone.now()-timedelta(seconds=1));q.refresh_from_db()
        self.assertEqual(public_process(q)['events'],[])

    def test_tc_int_494_export_cursor_and_expiry(self):
        """US452/454 AC478-02,480-02,481-03: durable cursor and expired isolation."""
        from pathlib import Path
        from apps.cyber.observation_logs import export_diagnostics,flush_diagnostics
        q,j=self.running();emit_process(q.pk,attempt=1,event={'kind':'stage','stage':'route','status':'RUNNING'})
        root=Path(self.directory.name)/'observability';export_diagnostics(after_id=0)
        before=sum(p.stat().st_size for p in root.glob('*.ndjson'));export_diagnostics()
        self.assertEqual(sum(p.stat().st_size for p in root.glob('*.ndjson')),before)
        CyberQuestion.all_objects.filter(pk=q.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        for p in root.glob('*.ndjson'):p.unlink()
        export_diagnostics(after_id=0);self.assertFalse(list(root.glob('*.ndjson')))
        with patch('apps.cyber.observation_logs.export_diagnostics',side_effect=OSError('PRIVATE_MARKER')),patch('sys.stderr') as err:flush_diagnostics()
        self.assertIn('EXPORT_IO_FAILED',str(err.write.call_args_list));self.assertNotIn('PRIVATE_MARKER',str(err.write.call_args_list))

    def test_tc_int_495_corrupt_cursor_resets_without_replay(self):
        """US452 AC478-01/481-03: invalid checkpoint never replays historical diagnostics."""
        from pathlib import Path
        from apps.cyber.observation_logs import export_diagnostics
        q,j=self.running();emit_process(q.pk,attempt=1,event={'kind':'stage','stage':'route','status':'RUNNING'})
        root=Path(self.directory.name)/'observability';root.mkdir();(root/'cursor.json').write_text('broken')
        with patch('sys.stderr') as err:export_diagnostics()
        self.assertFalse(list(root.glob('*.ndjson')));self.assertIn('EXPORT_CURSOR_RESET',str(err.write.call_args_list))
        self.assertEqual(json.loads((root/'cursor.json').read_text())['after_id'],CyberTrace.objects.order_by('-pk').first().pk)
