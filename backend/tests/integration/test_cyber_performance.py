"""Real ORM/graph/API contracts, with external providers supplied by existing fixtures."""
import json
import time
import uuid
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch

from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone

from apps.cyber.models import CyberTrace
from apps.cyber.performance import validate_snapshot
from tests.e2e import test_cyber_journeys as helpers


class PerformanceIntegrationTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention = None
    test_tc_e2e_002_no_evidence_partial_provider_failure = None
    test_tc_e2e_003_voice_cancel_risk_then_text = None
    test_tc_e2e_004_replace_delete_and_new_question = None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed = None

    def test_process_delivery_batches_keep_order_and_next_content_permission_fence(self):
        from apps.cyber.models import CyberEvent
        from apps.accounts.models import User
        question=self.ask('公开历史')
        question.events.all().delete()  # 清掉提交回执，按原定序号验证流式游标与顺序
        for seq in (1,2):
            CyberEvent.objects.create(question=question,seq=seq,type='process',payload={'stage':'plan','status':'COMPLETE'})
        draft=CyberEvent.objects.create(question=question,seq=3,type='draft',payload={'text':'不可发送'})
        response=self.api('get',f'/cyber/inquiries/{question.pk}/response',token=self.token)
        stream=iter(response.streaming_content)
        payload=next(stream).decode()
        frames=[json.loads(frame[6:]) for frame in payload.split('\n\n') if frame.startswith('data: ')]
        self.assertEqual([frame['seq'] for frame in frames],[1,2])
        dates=list(question.events.filter(type='process').values_list('emitted_at',flat=True))
        self.assertIsNotNone(dates[0]); self.assertEqual(dates[0],dates[1])
        User.objects.filter(pk=self.user.pk).update(status='DISABLED')
        remaining=b''.join(stream)
        self.assertIn(b'CYBER_INELIGIBLE',remaining)
        self.assertNotIn('不可发送'.encode(),remaining)
        draft.refresh_from_db(); self.assertIsNone(draft.emitted_at)

    def summary(self, question):
        rows = list(CyberTrace.objects.filter(question=question, tool='execution_audit'))
        self.assertEqual(len(rows), 1)
        data = rows[0].details
        self.assertTrue(validate_snapshot(data))
        self.assertEqual(sum(r['count'] for r in data['sql']['groups']), data['sql']['count'])
        self.assertTrue(all(r['ended_at'] is not None for r in data['operations']))
        self.assertTrue(all(r['elapsed_ms'] >= 0 for r in data['operations']))
        return data

    def test_single_lookup_checkpoints_before_transport_and_preserves_draft_tail(self):
        from apps.cyber.performance import mark_request
        from tests.cyber_contract_helpers import response
        self.upload_doc('楼道不得堆放杂物', title='楼道管理规约')
        question = self.ask('管理规约允许堆放杂物吗')
        observed = []
        def stream(messages, *, budget):
            budget.consume('llm', provider_request=True)
            question.refresh_from_db()
            observed.append(question.orchestration['tasks'][0]['status'])
            with budget.audit.operation('provider_request', kind='external_request', provider='LLM'):
                mark_request('LLM', model='test')
            question.refresh_from_db()
            observed.append(question.orchestration['tasks'][0]['status'])
            observed.append(question.budget['llm_remaining'] == budget.llm_remaining)
            wire = response(messages, '楼道不得堆放杂物。')
            split = wire.index('不得')
            yield wire[:split]
            observed.append(question.events.get(type='draft').payload['text'])
            yield wire[split:]
        with patch('apps.cyber.providers.chat_stream', side_effect=stream):
            frames = self.process_and_stream(question)
        self.assertEqual(observed, ['PLANNED', 'RUNNING', True, '楼道'])
        self.assertEqual(''.join(f['data']['text'] for f in frames if f['type']=='draft'), '楼道不得堆放杂物。')
        self.assertEqual([f['data']['text'] for f in frames if f['type']=='delta'], ['楼道不得堆放杂物。'])
        self.assertEqual([f['type'] for f in frames if f['type'] in ('sources','delta','done')],
                         ['sources','delta','done'])
        self.assertEqual(frames[-1]['type'], 'done')
        self.assertEqual(self.summary(question)['counters']['model_requests'], 1)

    def test_live_archive_and_review_debit_share_checkpoint(self):
        from apps.cyber.contracts import current_budget
        from apps.cyber.performance import mark_request
        from apps.cyber import privacy
        self.upload_doc('楼道不得堆放杂物', title='楼道管理规约')
        question = self.ask('管理规约允许堆放杂物吗')
        record = []
        original = privacy.chat

        def review(messages):
            budget = current_budget.get()
            record.append(question.events.filter(type='delta').exists())
            with budget.audit.operation('provider_request', kind='external_request', provider='LLM'):
                mark_request('LLM', model='test')
            question.refresh_from_db()
            record.append(question.events.filter(type='delta').exists())
            record.append(question.budget['llm_remaining'])
            return original(messages)

        with patch('apps.cyber.live_stream.enabled', return_value=True), \
                patch('apps.cyber.live_stream._send', return_value=True), \
                patch('apps.cyber.privacy.chat', side_effect=review):
            frames = self.process_and_stream(question)
        self.assertEqual(frames[-1]['type'], 'done')
        self.assertEqual(record[:2], [False, True])
        self.assertTrue(question.events.filter(type='draft').exists())
        self.assertEqual(question.events.filter(type='delta').count(), 1)

    def test_reserved_lookup_is_debited_once_and_plan_saved_before_http(self):
        from apps.cyber.jobs import claim_job, execute_job
        from apps.cyber.performance import mark_request
        from tests.cyber_contract_helpers import response
        self.upload_doc('楼道不得堆放杂物', title='楼道管理规约')
        question = self.ask('管理规约允许堆放杂物吗')
        job = claim_job('QUESTION', reserve_tool=True)
        question.refresh_from_db()
        self.assertEqual(question.budget['tool_remaining'], question.budget['tools'] - 1)
        seen = []

        def stream(messages, *, budget):
            budget.consume('llm', provider_request=True)
            with budget.audit.operation('provider_request', kind='external_request', provider='LLM'):
                mark_request('LLM', model='test')
            question.refresh_from_db()
            seen.append((question.orchestration['tasks'][0]['status'], budget.tool_remaining,
                         question.budget['tool_remaining']))
            yield response(messages, '楼道不得堆放杂物。')

        with patch('apps.cyber.live_stream.enabled', return_value=True), \
                patch('apps.cyber.live_stream._send', return_value=True), \
                patch('apps.cyber.providers.chat_stream', side_effect=stream):
            self.assertTrue(execute_job(job.pk, claimed=job))
        job.refresh_from_db()
        self.assertEqual(job.state, 'COMPLETE')
        self.assertIsNone(job.lease_until)
        self.assertTrue(question.traces.filter(tool='execution_audit').exists())
        question.refresh_from_db()
        self.assertEqual(question.state, 'COMPLETE')
        self.assertEqual(seen, [('RUNNING', 7, 7)])
        self.assertEqual(question.budget['tool_remaining'], 7)
        self.assertFalse(hasattr(job, '_reserved_tool'))

    def test_no_lookup_refunds_reservation_at_publication(self):
        from apps.cyber.jobs import claim_job, execute_job
        question = self.ask('你是谁')
        job = claim_job('QUESTION', reserve_tool=True)
        execute_job(job.pk, claimed=job)
        question.refresh_from_db()
        self.assertEqual(question.state, 'COMPLETE')
        self.assertEqual(question.budget['tool_remaining'], question.budget['tools'])

    def test_delivery_timing_excludes_receipt_and_is_stable_across_replay(self):
        from apps.cyber.views import delivery_ms
        self.upload_doc('楼道不得堆放杂物', title='楼道管理规约')
        question = self.ask('管理规约允许堆放杂物吗')
        self.assertEqual(delivery_ms(question), {})
        self.process_and_stream(question)
        first = delivery_ms(question)
        self.assertLessEqual(first['draft'], first['delta'])
        self.assertLessEqual(first['delta'], first['done'])
        replay = self.api('get', f'/cyber/inquiries/{question.pk}/response', token=self.token)
        self.assertIn(b'"done"', b''.join(replay.streaming_content))
        record = self.api('get', f'/admin/cyber/audits/{question.pk}', token=self.admin_token).data['results'][0]
        self.assertEqual(record['delivery_ms'], first)

    def test_simple_factual_fast_mode_does_not_leak_into_legal_analysis(self):
        from apps.cyber import providers
        self.upload_doc('门禁卡补办请到服务台', title='门禁管理规约')
        self.upload_doc('物业合同终止后须移交资料', kind='LAW')
        calls = []
        stream = providers.chat_stream

        def capture(*args, **kwargs):
            calls.append(providers.fast_response.get())
            yield from stream(*args, **kwargs)

        with patch.object(providers, 'chat_stream', capture):
            for query in ('管理规约里门禁卡在哪补办', '物业合同终止的法律依据'):
                question = self.ask(query)
                self.assertEqual(self.process_and_stream(question)[-1]['type'], 'done')
                self.assertFalse(providers.fast_response.get())
                self.risk(question)
        self.assertEqual(calls, [True, False])

    def test_completed_attempt_admin_contract_and_public_isolation(self):
        question = self.ask('你是谁')
        events = self.process_and_stream(question)
        question.refresh_from_db()
        self.assertEqual(question.state, 'COMPLETE')
        data = self.summary(question)
        self.assertGreater(data['final_answer_ms'], 0)
        self.assertIsNotNone(data['first_event_ms'])  # 路由阶段即发布思考提示，不再等模型首 token。
        self.assertIn('publish', [r['stage'] for r in data['operations'] if r['kind'] == 'stage'])
        self.assertEqual(data['counters']['external_requests'], 0)  # Providers are mocked, no phantom requests.
        response = self.api('get', f'/admin/cyber/audits/{question.pk}', token=self.admin_token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['results'][0]['execution_audits'], [data])
        self.assertNotIn('execution_audit', json.dumps(events))
        self.assertEqual(self.api('get', f'/admin/cyber/audits/{question.pk}', token=self.token).status_code, 403)

    def test_knowledge_query_candidates_sources_and_no_private_text(self):
        import struct
        from apps.cyber.models import CyberDocument, CyberChunk
        document = CyberDocument.objects.create(title='法律材料', kind='LAW', active=True, state='READY')
        CyberChunk.objects.create(document=document, revision=1, chunk_no=0, locator='p1',
            text='法律规定应当依法表决', dimension=2, model_fingerprint='test', embedding=struct.pack('<ff', 1., 0.))
        question = self.ask('违法怎么判定')
        self.process_and_stream(question)
        data = self.summary(question)
        queries = [r for r in data['operations'] if r['kind'] == 'query']
        self.assertEqual(len(queries), 1)
        self.assertEqual(queries[0]['source'], 'LAW')
        self.assertGreaterEqual(queries[0]['candidate_count'], 1)
        self.assertEqual(queries[0]['task_id'], 't1')
        self.assertEqual(data['counters']['logical_queries'], 1)
        self.assertIn('knowledge', {r['purpose'] for r in data['sql']['groups']})
        self.assertNotIn('违法怎么判定', json.dumps(data, ensure_ascii=False))
        self.assertNotIn('法律规定应当依法表决', json.dumps(data, ensure_ascii=False))

    def test_failure_closes_stage_and_does_not_invent_final_answer(self):
        with patch('apps.cyber.providers.chat', return_value='PRIVATE_INVALID_JSON'):
            question = self.ask('无法匹配的独立业务查询')
            self.process_and_stream(question)
        question.refresh_from_db()
        self.assertEqual(question.state, 'FAILED')
        data = self.summary(question)
        self.assertIsNone(data['final_answer_ms'])
        self.assertTrue(any(r['status'] == 'FAILED' for r in data['operations']))
        self.assertNotIn('PRIVATE_INVALID_JSON', json.dumps(data))


class ParallelGraphAuditTests(TransactionTestCase):
    def test_real_graph_parallel_tasks_preserve_actors_and_sql_scopes(self):
        from apps.cyber.contracts import Budget, current_budget
        from apps.cyber.graph import run_graph
        from apps.cyber.observability import scope
        from apps.cyber.performance import ExecutionAudit
        audit = ExecutionAudit(attempt=1, queued_at=timezone.now())
        audit.tasks = {0: SimpleNamespace(id='t1', expert='case'), 1: SimpleNamespace(id='t2', expert='legal')}
        budget = Budget(time.monotonic() + 15, audit=audit, max_parallel=2)
        barrier = Barrier(2, timeout=5)
        completed = {}
        def delegate(index):
            barrier.wait()
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                self.assertEqual(cursor.fetchone()[0], 1)
            return {'index': index}
        def collect(batch):
            completed.update({row['index']: row for row in batch})
        def snapshot():
            return {'ready_task_ids': [i for i in audit.tasks if i not in completed], 'results': dict(completed)}
        nodes = dict.fromkeys(('route', 'plan', 'retrieve', 'expert', 'dispatch', 'fuse', 'review', 'publish'), lambda: None)
        nodes.update(delegate=delegate, collect=collect)
        token = current_budget.set(budget)
        observation_token = scope.set((uuid.uuid4(), 1, 'route', None))
        try:
            run_graph(nodes, lambda: len(completed) < 2, snapshot=snapshot, user=None, budget=budget)
        finally:
            scope.reset(observation_token)
            current_budget.reset(token)
        audit.finish('COMPLETE')
        data = audit.snapshot()
        self.assertTrue(validate_snapshot(data))
        self.assertEqual(set(completed), {0, 1})
        tasks = [r for r in data['operations'] if r['name'] == 'delegate']
        self.assertEqual({(r['task_id'], r['actor']) for r in tasks}, {('t1', 'case'), ('t2', 'legal')})
        self.assertEqual(data['sql']['count'], 2)
        self.assertEqual({g['task_id'] for g in data['sql']['groups']}, {'t1', 't2'})
        self.assertTrue(all(g['stage'] == 'expert' for g in data['sql']['groups']))
        first, second = sorted(tasks, key=lambda row: row['offset_ms'])
        self.assertLess(second['offset_ms'], first['offset_ms'] + first['elapsed_ms'])
