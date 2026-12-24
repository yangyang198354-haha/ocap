"""Real graph/API/jobs/ORM; only external model responses replaced."""
import json
import uuid
from datetime import timedelta
from unittest.mock import patch
from django.test import tag
from django.utils import timezone
from apps.cyber import providers
from apps.cyber.models import CyberJob, CyberQuestion
from apps.cyber.jobs import claim_job, execute_job
from tests.e2e import test_cyber_journeys as helpers

@tag('integration')
class LangGraphIntegrationTests(helpers.CyberJourneyTests):
    def test_tc_int_486_history_eight_turn_and_8000_character_limits(self):
        """US-438 AC-463-02: actual session ORM history stays within both limits."""
        from apps.cyber.models import CyberSession, CyberEvent
        from apps.cyber.sessions import load_context
        session=CyberSession.objects.create(user=self.user)
        history_start=timezone.now()-timedelta(seconds=10)
        for index in range(10):
            q=CyberQuestion.objects.create(user=self.user,session=session,question=f'历史{index}',notice_version='test',client_request_id=uuid.uuid4(),state='COMPLETE')
            # Native Windows can give several inserts the same wall-clock timestamp.
            CyberQuestion.objects.filter(pk=q.pk).update(created_at=history_start+timedelta(seconds=index))
            CyberEvent.objects.create(question=q,seq=1,type='delta',payload={'text':'短答'})
        context=load_context(self.user,session.pk,limit=100)
        self.assertEqual(len(context['turns']),8)
        self.assertNotIn('历史0',[t['question'] for t in context['turns']])
        self.assertLessEqual(len(json.dumps(context,ensure_ascii=False)),8000)
        q=CyberQuestion.objects.create(user=self.user,session=session,question='超长最新答复',notice_version='test',client_request_id=uuid.uuid4(),state='COMPLETE')
        CyberEvent.objects.create(question=q,seq=1,type='delta',payload={'text':'界'*8001})
        context=load_context(self.user,session.pk)
        self.assertNotEqual(context['turns'],[])
        self.assertLessEqual(len(context['turns'][-1]['text']),600)
        self.assertLessEqual(len(json.dumps(context,ensure_ascii=False)),8000)
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None

    def classified(self, actions, handler=None):
        original=providers.chat
        def model(messages):
            if messages[0]['content'].startswith('只输出JSON'):return json.dumps({'actions':actions})
            if handler:
                value=handler(messages)
                if value is not None:return value
            return original(messages)
        return patch.object(providers,'chat',side_effect=model)

    def test_tc_int_488_repeated_query_embeds_once(self):
        """同一问题的多专家检索复用查询向量。"""
        self.upload_doc()
        from apps.cyber import rag, providers
        calls=[]
        def embed(texts):
            calls.append(texts)
            return [[1.,0.] for _ in texts]
        with patch.object(providers,'embed',side_effect=embed):
            rag.clear_vector_cache()
            first=rag.search('事实529',limit=5)
            second=rag.search('事实529',limit=5)
        self.assertTrue(first); self.assertEqual(len(calls),1)
        self.assertEqual([hit.document_id for hit in first],[hit.document_id for hit in second])

    def test_tc_int_487_generation_streams_thinking_and_draft_before_answer(self):
        """生成期思考/草稿实时可见，正式 delta 仍只在审核通过后发布。"""
        self.upload_doc()
        def streaming(messages, *, budget):
            budget.consume('llm')
            if 'evidence_packet' not in messages[1]['content']:
                # 意图分类同样走流式，交给既有分类器假实现。
                yield providers.chat(messages)
                return
            sink = providers.current_reasoning.get()
            if sink:
                sink('先核对本次材料。')
            from tests.cyber_contract_helpers import response
            data=response(messages,'草案第一段。草案第二段。')
            yield data[:len(data)//2]
            yield data[len(data)//2:]
        with patch.object(providers, 'chat_stream', side_effect=streaming):
            question = self.ask('公开历史')
            events = self.process_and_stream(question)
        types = [event['type'] for event in events]
        self.assertIn('thinking', types)
        self.assertIn('draft', types)
        self.assertLess(types.index('thinking'), types.index('sources'))
        self.assertLess(types.index('draft'), types.index('sources'))
        self.assertIn('先核对本次材料', ''.join(e['data']['text'] for e in events if e['type'] == 'thinking'))
        self.assertIn('草案第一段', ''.join(e['data']['text'] for e in events if e['type'] == 'draft'))
        self.assertIn('草案第一段', ''.join(e['data']['text'] for e in events if e['type'] == 'delta'))
        record = self.api('get', f'/admin/cyber/audits/{question.pk}', token=self.admin_token).data['results'][0]
        self.assertFalse(any(e['type'] in ('draft', 'thinking') for e in record['sent_events']))

    def test_tc_int_470_graph_metadata_admin_and_replay(self):
        """US-432/436/439/443/444 AC-457-01,461-01,464-01,468-01/02,469-01."""
        question=self.ask('你是谁'); events=self.process_and_stream(question); question.refresh_from_db()
        meta=question.orchestration
        self.assertEqual(meta['engine'],'langgraph');self.assertTrue(meta['published'])
        self.assertEqual(meta['tasks'][0]['status'],'COMPLETE');self.assertIn('elapsed_ms',meta['tasks'][0])
        self.assertNotIn('question',meta);self.assertNotIn('materials',str(meta));self.assertNotIn('你是谁',json.dumps(meta,ensure_ascii=False))
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{question.pk}',token=self.token).status_code,403)
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{question.pk}',token=self.admin_token).status_code,200)
        from apps.cyber.orchestrator import answer
        count=question.events.count()
        with patch.object(providers,'chat',side_effect=AssertionError('completed request reexecuted')):answer(question.pk)
        self.assertEqual(question.events.count(),count)
        self.assertEqual(events[-1]['type'],'done')

    def test_tc_int_471_dependencies_receive_predecessor_result(self):
        """US-434/435/438/440 AC-459-01,460-01,463-01,465-01."""
        self.upload_doc('案件事实529',kind='GENERAL');self.upload_doc('法律适用事实529',kind='LAW')
        actions=[{'action':'knowledge','domain':'GENERAL','query':'事实529','task_id':'t1'}, {'action':'legal','domain':'LAW','query':'事实529','task_id':'t2','depends_on':['t1']}]
        with self.classified(actions):
            q=self.ask('先核查小区事实，再解释法律');events=self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'COMPLETE')
        legal=next(json.loads(m[1]['content']) for m in self.messages if m[0]['content'].startswith('你是legal'))
        self.assertEqual(len(legal['dependency_results']),1)
        self.assertIn('公开事实529',legal['dependency_results'][0]['text'])
        self.assertEqual([t['status'] for t in q.orchestration['tasks']],['COMPLETE','COMPLETE'])

    def test_tc_int_472_skip_failed_dependency_has_no_dependent_generation(self):
        """US-434/440 AC-459-02,465-02."""
        self.upload_doc('资料事实529');self.upload_doc('法律事实529',kind='LAW')
        actions=[{'action':'knowledge','domain':'GENERAL','query':'事实529','task_id':'t1'}, {'action':'legal','domain':'LAW','query':'事实529','task_id':'t2','depends_on':['t1'],'on_failure':'skip_dependents'}]
        seen=[]
        def handler(messages):
            system=messages[0]['content']
            if system.startswith('你是community'):raise providers.ProviderError('PROVIDER_READ_TIMEOUT')
            if system.startswith('你是legal'):seen.append('legal')
        with self.classified(actions,handler):
            q=self.ask('先查询再解释');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(seen,[])
        self.assertEqual(q.orchestration['tasks'][1]['status'],'SKIPPED')

    def test_tc_int_473_frozen_retry_does_not_call_model(self):
        """US-439/442 AC-464-01/02,467-01."""
        q=self.ask('你是谁'); job=claim_job('QUESTION')
        CyberQuestion.objects.filter(pk=q.pk).update(orchestration={'engine':'langgraph','owner_attempt':1})
        with patch.object(providers,'chat',side_effect=AssertionError('retry must not replan')):execute_job(job.pk)
        q.refresh_from_db();self.assertEqual(q.state,'FAILED')
        self.assertEqual(q.events.get(type='error').payload['code'],'EXECUTION_INTERRUPTED')

    def test_tc_int_474_expired_attempt_cannot_terminal_write(self):
        """US-442 AC-467-02: expired child differs from supervisor timeout authority."""
        from apps.cyber.orchestrator import terminal
        q=self.ask('你是谁'); job=claim_job('QUESTION')
        CyberQuestion.objects.filter(pk=q.pk).update(state='RUNNING')
        CyberJob.objects.filter(pk=job.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        terminal(q.pk,'CANCELLED',attempt=job.attempts)
        q.refresh_from_db()
        self.assertEqual(q.state,'RUNNING')
        self.assertFalse(q.events.filter(type='error').exists())

    def test_tc_int_475_no_remote_tracing_even_if_environment_enabled(self):
        """US-441 AC-466-02,470-01."""
        import os
        with patch.dict(os.environ,{'LANGSMITH_TRACING':'true','LANGSMITH_API_KEY':'test-only-not-real','LANGSMITH_ENDPOINT':'https://trace.invalid'}),patch('requests.sessions.Session.request',side_effect=AssertionError('unexpected network')):
            q=self.ask('你是谁');events=self.process_and_stream(q)
        self.assertEqual(events[-1]['type'],'done')

    def test_tc_int_477_expired_execution_cannot_complete_job(self):
        """US-442 AC-467-02: stale child must not mark leased job complete."""
        q=self.ask('你是谁'); job=claim_job('QUESTION')
        CyberQuestion.objects.filter(pk=q.pk).update(state='RUNNING')
        CyberJob.objects.filter(pk=job.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        execute_job(job.pk)
        job.refresh_from_db()
        self.assertEqual(job.state,'RUNNING')
        self.assertFalse(q.events.filter(type__in=['delta','done']).exists())

    def test_tc_int_476_invalid_profile_fails_closed_and_resets_budget(self):
        """US-432/441 AC-457-02,466-02."""
        from pathlib import Path
        from apps.cyber.contracts import current_budget
        q=self.ask('你是谁')
        with patch.object(Path,'read_bytes',return_value=b'{}'):events=self.process_and_stream(q)
        self.assertEqual(events[-1]['data']['code'],'PROFILE_INVALID')
        self.assertFalse(any(e['type']=='delta' for e in events));self.assertIsNone(current_budget.get())

    def test_tc_int_478_continue_and_trace_transport_disabled(self):
        """US-434/440/441 AC-459-02,465-02,466-02."""
        self.upload_doc('资料事实529');self.upload_doc('法律事实529',kind='LAW')
        actions=[{'action':'knowledge','domain':'GENERAL','query':'事实529','task_id':'t1'}, {'action':'legal','domain':'LAW','query':'事实529','task_id':'t2','depends_on':['t1'],'on_failure':'continue'}]
        def handler(messages):
            if messages[0]['content'].startswith('你是community'):raise providers.ProviderError('PROVIDER_READ_TIMEOUT')
        import os
        with self.classified(actions,handler),patch.dict(os.environ,{'LANGSMITH_TRACING':'true','LANGSMITH_API_KEY':'fixture-only-not-real','LANGSMITH_ENDPOINT':'https://trace.invalid'}),patch('langsmith.client.Client.create_run',side_effect=AssertionError('remote trace')),patch('langsmith.client.Client.update_run',side_effect=AssertionError('remote trace')),patch('httpx.Client.send',side_effect=AssertionError('network trace')):
            q=self.ask('先查询再解释');events=self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.orchestration['tasks'][1]['status'],'COMPLETE')
        legal=next(json.loads(m[1]['content']) for m in self.messages if m[0]['content'].startswith('你是legal'))
        self.assertEqual(legal['dependency_results'][0]['status'],'FAILED')
        self.assertEqual(events[-1]['data']['outcome'],'PARTIAL_FAILURE')

    def test_tc_int_479_transitive_revocation_blocks_downstream_model(self):
        """US-438/441 AC-463-01/466-02: inherited facts retain ancestor provenance."""
        import struct
        from apps.cyber.models import CyberDocument,CyberChunk
        document=CyberDocument.objects.create(title='案件来源',kind='CASE',active=True,state='READY')
        CyberChunk.objects.create(document=document,revision=1,chunk_no=0,text='案件事实529',locator='page:1',embedding=struct.pack('<ff',1.,0.),dimension=2,model_fingerprint='test')
        self.upload_doc('法律事实529',kind='LAW');self.upload_doc('小区事实529')
        actions=[{'action':'case','domain':'CASE','query':'事实529','task_id':'t1'}, {'action':'legal','domain':'LAW','query':'事实529','task_id':'t2','depends_on':['t1']}, {'action':'knowledge','domain':'GENERAL','query':'事实529','task_id':'t3','depends_on':['t2']}]
        called=[]
        def handler(messages):
            system=messages[0]['content']
            if system.startswith('你是legal'):
                document.active=False;document.save()
                return '根据前序案件事实529，法律分析仍需核实。'
            if system.startswith('你是community'):called.append('third')
        with self.classified(actions,handler):
            q=self.ask('先案件再法律最后小区解释');events=self.process_and_stream(q)
        self.assertEqual(called,[],'revoked ancestor facts reached third model')
        self.assertFalse(any(e['type']=='delta' for e in events))

    def test_tc_int_480_metadata_nested_arbitrary_text_rejected(self):
        """US-443 AC-468-02: closed metadata values, not just keys."""
        import copy
        from apps.cyber.execution import diagnostic_projection
        q=self.ask('你是谁');self.process_and_stream(q);q.refresh_from_db()
        for field,value in [('time',{'start':{'secret':'raw identity'},'end':None}),('expert','private raw identity'),('hit_count',{'secret':'raw'})]:
            data=copy.deepcopy(q.orchestration);data['tasks'][0][field]=value
            with self.subTest(field=field),self.assertRaises((ValueError,TypeError)):diagnostic_projection(data)
        data=copy.deepcopy(q.orchestration);data['tasks'][0]['arbitrary']='secret'
        with self.assertRaises(ValueError):diagnostic_projection(data)

    def test_tc_int_481_direct_model_question_uses_configuration(self):
        """US-432 AC-457-01/03: direct question is distinct from brand introduction."""
        with self.classified([{'action':'selfintro','domain':'identity'}]):
            events=self.process_and_stream(self.ask('你是什么模型'))
        text=''.join(e['data'].get('text','') for e in events)
        self.assertIn('模型标识',text)
        self.assertNotIn('5520',text)

    def test_tc_int_487_business_search_source_limit(self):
        """关键词检索只取 8 条依据，列表类查询仍保留 20 条。"""
        import time
        from apps.cyber.planning import build_plan
        from apps.cyber.routing import RouteAction, RoutePlan
        from apps.cyber.persona import load_profile
        from apps.cyber.skill_registry import execute_skill
        from apps.cyber.contracts import Budget
        profile=load_profile()
        for action,query,expected in [('search','物业',8),('recent','',20)]:
            plan=build_plan(RoutePlan([RouteAction(action,'public_info',query=query)]),profile=profile)
            with patch('apps.cyber.skills.query_skill',return_value=[]) as query_skill:
                execute_skill(plan.tasks[0],user=self.user,budget=Budget(time.monotonic()+10),plan=plan)
            self.assertEqual(query_skill.call_args.kwargs['limit'],expected)

    def test_tc_int_482_skill_bad_input_executes_no_query(self):
        """US-437 AC-462-02: reject actual runtime input before charging/query."""
        import time
        from apps.cyber.planning import build_plan
        from apps.cyber.routing import RouteAction,RoutePlan
        from apps.cyber.persona import load_profile
        from apps.cyber.skill_registry import execute_skill
        from apps.cyber.contracts import Budget
        p=build_plan(RoutePlan([RouteAction('search','my_claims',query='x'*2001)]),profile=load_profile())
        budget=Budget(time.monotonic()+10)
        with self.assertRaisesRegex(ValueError,'SKILL_INVALID'):execute_skill(p.tasks[0],user=self.user,budget=budget,plan=p)
        self.assertEqual(budget.tool_remaining,8)

    def test_tc_int_483_cancelled_graph_never_dispatches_model(self):
        """US-442 AC-467-02."""
        from apps.cyber.orchestrator import answer
        q=self.ask('你是谁')
        self.assertEqual(self.api('post',f'/cyber/inquiries/{q.pk}/disconnect',{},token=self.token).status_code,200)
        with patch.object(providers,'chat',side_effect=AssertionError('cancelled model call')):answer(q.pk)
        q.refresh_from_db();self.assertEqual(q.state,'CANCELLED')
        self.assertFalse(q.events.filter(type__in=['delta','done']).exists())

    def test_tc_int_484_new_attempt_is_not_overwritten_by_old_attempt(self):
        """US-442 AC-467-02: superseded attempt cannot terminate or complete."""
        from apps.cyber.orchestrator import terminal,answer
        q=self.ask('你是谁');job=claim_job('QUESTION')
        CyberQuestion.objects.filter(pk=q.pk).update(state='RUNNING')
        CyberJob.objects.filter(pk=job.pk).update(attempts=2)
        with patch.object(providers,'chat',side_effect=AssertionError('old attempt model call')):
            answer(q.pk,attempt=1);terminal(q.pk,'CANCELLED',attempt=1)
        q.refresh_from_db();job.refresh_from_db()
        self.assertEqual(q.state,'RUNNING');self.assertEqual(job.attempts,2)
        self.assertFalse(q.events.filter(type='error').exists())

    def test_tc_int_485_input_material_entities_are_preserved_for_experts(self):
        """US-438/441 AC-463-01/466-02: 输入侧不脱敏，保证检索与专家理解原文。"""
        self.upload_doc('案件资料主体测试甲，事实529');self.upload_doc('法律资料主体测试乙，事实529',kind='LAW')
        actions=[{'action':'knowledge','domain':'GENERAL','query':'事实529','task_id':'t1'},{'action':'legal','domain':'LAW','query':'事实529','task_id':'t2','depends_on':['t1']}]
        def privacy(messages):
            if '识别全部个人' in messages[0]['content']:
                text=messages[1]['content'];return json.dumps({'complete':True,'entities':[name for name in ('测试甲','测试乙') if name in text]})
            return '{"safe":true}'
        with self.classified(actions),patch('apps.cyber.privacy.chat',side_effect=privacy):
            events=self.process_and_stream(self.ask('先小区再法律'))
        expert_messages=[m for m in self.messages if m[0]['content'].startswith('你是')]
        legal=next(m[1]['content'] for m in expert_messages if m[0]['content'].startswith('你是legal'))
        self.assertNotIn('相关主体',legal)
        self.assertEqual(events[-1]['type'],'done')

    def test_specific_clarification_passes_privacy_and_content_review(self):
        action = {'action':'clarify','domain':'identity','clarify':'杨主任电话13812345678'}
        with self.classified([action]),patch('apps.cyber.privacy.chat',side_effect=[
                '{"complete":true,"entities":["杨主任"]}','{"safe":true}']) as gate:
            question = self.ask('如何才能联系杨主任')
            events = self.process_and_stream(question)
        question.refresh_from_db()
        self.assertEqual((question.state, question.outcome), ('COMPLETE', 'CLARIFY'),str(list(question.events.filter(type='error').values('payload'))))
        answer = ''.join(e['data']['text'] for e in events if e['type'] == 'delta')
        self.assertTrue(answer)
        self.assertEqual(gate.call_count,2)
        self.assertTrue(all(task['status'] == 'COMPLETE' for task in question.orchestration['tasks']))
        self.assertFalse(any(e['type'] == 'process' and e['data'].get('kind') == 'task' and e['data']['status'] in ('FAILED','SKIPPED') for e in events))
        self.assertNotIn('13812345678', answer)
        self.assertNotIn('杨主任', answer)
        self.assertFalse(any(e['type'] in ('draft', 'error') for e in events))

    def test_independent_answer_survives_failure_and_dependency_is_skipped(self):
        self.upload_doc('小区事实529',kind='GENERAL')
        import struct
        from apps.cyber.models import CyberDocument, CyberChunk
        document=CyberDocument.objects.create(title='案件材料',kind='CASE',active=True,state='READY')
        CyberChunk.objects.create(document=document,revision=1,chunk_no=0,text='案件事实529',locator='page:1',
            embedding=struct.pack('<ff',1.,0.),dimension=2,model_fingerprint='test')
        self.upload_doc('法律事实529',kind='LAW')
        actions=[{'action':'case','domain':'CASE','query':'事实529','task_id':'t1'},
                 {'action':'legal','domain':'LAW','query':'事实529','task_id':'t2','depends_on':['t1']},
                 {'action':'knowledge','domain':'GENERAL','query':'事实529','task_id':'t3'}]
        legal=[]
        def handler(messages):
            if messages[0]['content'].startswith('你是legal'):
                legal.append(messages)
        from apps.cyber import skill_registry
        original_execute=skill_registry.execute_skill
        def failed_case(task,**kwargs):
            if task.expert=='case':raise providers.ProviderError('PROVIDER_READ_TIMEOUT')
            return original_execute(task,**kwargs)
        with self.classified(actions,handler),patch.object(skill_registry,'execute_skill',side_effect=failed_case):
            q=self.ask('案件、法律与小区事实');events=self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual((q.state,q.outcome),('COMPLETE','PARTIAL_FAILURE'))
        self.assertEqual([t['status'] for t in q.orchestration['tasks']],['FAILED','SKIPPED','COMPLETE'])
        self.assertEqual([t['error_code'] for t in q.orchestration['tasks']],['PROVIDER_READ_TIMEOUT','DEPENDENCY_FAILED',None])
        self.assertEqual(legal,[])
        self.assertTrue(any(e['type']=='delta' for e in events))
        failed=[e['data']['code'] for e in events if e['type']=='process' and e['data'].get('kind')=='task' and e['data']['status'] in ('FAILED','SKIPPED')]
        self.assertEqual(failed,['PROVIDER_READ_TIMEOUT','DEPENDENCY_FAILED'])

    def test_no_new_generation_with_insufficient_budget_and_metrics_are_numeric(self):
        from apps.cyber.contracts import Budget
        self.upload_doc()
        base_stream = providers.chat_stream
        def guarded(messages, *, budget):
            # 分类器也走流式；这里只禁止证据生成真正开始。
            if 'evidence_packet' in messages[1]['content']:
                raise AssertionError('generation must not start')
            yield from base_stream(messages, budget=budget)
        with patch.object(Budget,'can_start',return_value=False), patch.object(providers,'chat_stream',side_effect=guarded):
            q=self.ask('公开历史');events=self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.state,'FAILED')
        self.assertEqual(events[-1]['data']['code'],'TASK_BUDGET_INSUFFICIENT')
        timings=list(q.traces.filter(tool__in=['queue_wait','db_query','stage_duration']).values('tool','elapsed_ms','hit_count','details'))
        self.assertTrue(timings)
        self.assertTrue(all(type(t['elapsed_ms']) is int and t['elapsed_ms']>=0 and not t['details'] for t in timings))
        self.assertGreater(q.traces.get(tool='db_query').hit_count,0)

    def test_stage_timings_and_first_generated_event_are_persisted(self):
        self.upload_doc()
        q=self.ask('公开历史');self.process_and_stream(q)
        self.assertEqual(q.traces.filter(tool='stage_duration').count(),6)
        self.assertEqual(q.traces.get(tool='first_event').hit_count,1)
        self.assertEqual(q.traces.get(tool='queue_wait').hit_count,1)

    def test_failed_review_still_records_its_stage_duration(self):
        from apps.cyber.privacy import PrivacyError
        with patch('apps.cyber.orchestrator.protect',side_effect=PrivacyError('OUTPUT_REJECTED_OTHER')):
            q=self.ask('你是谁');events=self.process_and_stream(q)
        self.assertEqual(events[-1]['data']['code'],'OUTPUT_REJECTED_OTHER')
        self.assertEqual(q.traces.filter(stage='review',tool='stage_duration').count(),1)
