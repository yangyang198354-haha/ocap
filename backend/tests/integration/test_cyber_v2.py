"""US-420..430 v2 real ORM/HTTP integration; external providers only are fake."""
import uuid
from datetime import timedelta
from unittest.mock import patch
from django.test import tag
from django.core.management import call_command
from django.utils import timezone
from tests.e2e import test_cyber_journeys as journey_helpers
from apps.cyber.models import CyberSession,CyberQuestion,CyberEvent,CyberRisk,CyberTrace,CyberJob
from apps.cyber.sessions import load_context
from apps.cyber.skills import query_skill
from apps.cyber.jobs import claim_job
@tag('integration')
class CyberV2IntegrationTests(journey_helpers.CyberJourneyTests):
    def test_legacy_history_and_followup_use_only_final_approved_content(self):
        q = self.ask('近期公告')
        url = f'/cyber/meditations/{q.session_id}'
        CyberEvent.objects.create(question=q, seq=2, type='delta', payload={'text': '内部草案'})
        CyberEvent.objects.create(question=q, seq=3, type='revision', payload={'text': '最终答复'})
        for state in ('RUNNING', 'FAILED', 'CANCELLED', 'COMPLETE'):
            with self.subTest(state=state):
                CyberQuestion.objects.filter(pk=q.pk).update(state=state)
                expected = '最终答复' if state == 'COMPLETE' else ''
                history = self.api('get', url, token=self.token).data['rounds'][0]
                self.assertEqual(history['text'], expected)
                context = load_context(self.user, q.session_id)
                self.assertEqual([t['text'] for t in context['turns']], [expected] if expected else [])

    def test_session_gate_follows_current_membership(self):
        from apps.residency.models import ResidentApplication
        def capability():
            return self.api('get', '/cyber/capabilities', token=self.token).data
        self.assertTrue(capability()['eligible'])
        self.membership.ended_at = timezone.now()
        self.membership.save(update_fields=['ended_at'])
        self.assertEqual(capability()['gate'], 'CERTIFY')
        ResidentApplication.objects.create(applicant=self.user, unit=self.membership.unit)
        self.assertEqual(capability()['gate'], 'RESIDENT_PENDING')
        self.assertEqual(self.api('get', '/cyber/meditations', token=self.token).status_code, 403)
        self.user.phone = None
        self.user.save(update_fields=['phone'])
        self.assertEqual(capability()['gate'], 'PHONE')

    def test_session_list_actions_are_member_scoped_and_preserve_audit(self):
        q = self.ask('近期公告')
        url = f'/cyber/meditations/{q.session_id}'
        other, token = self.make_resident(self.membership.unit)
        self.assertEqual(self.api('get', '/cyber/meditations', token=token).data['items'], [])
        self.assertEqual(self.api('put', url, {'title': '其他住户'}, token=token).status_code, 404)
        self.assertEqual(self.api('delete', url, token=token).status_code, 404)
        self.assertEqual(self.api('get', '/cyber/meditations', token=self.token).data['items'][0]['title'], '近期公告')
        self.assertEqual(self.api('put', url, {'title': ' '}, token=self.token).status_code, 400)
        self.assertEqual(self.api('put', url, {'title': ' 新标题 '}, token=self.token).status_code, 200)
        self.assertEqual(self.api('get', '/cyber/meditations', token=self.token).data['items'][0]['title'], '新标题')
        self.assertEqual(self.api('get', '/cyber/meditations?q=公告', token=self.token).data['items'], [])
        self.assertEqual(len(self.api('get', '/cyber/meditations?q=标题', token=self.token).data['items']), 1)
        self.assertEqual(self.api('delete', url, token=self.token).status_code, 204)
        self.assertEqual(self.api('get', url, token=self.token).status_code, 404)
        self.assertEqual(self.api('get', '/cyber/meditations', token=self.token).data['items'], [])
        self.assertTrue(CyberQuestion.objects.filter(pk=q.pk).exists())

    # Do not duplicate inherited regression journeys in this layer.
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None
    def test_tc_int_440_recent_not_title_search(self):
        """US-420/421 AC-444-02 AC-445-01/02."""
        from apps.content.models import ContentPost
        now=timezone.now()
        for title,status,stamp in [('道路维修','PUBLISHED',now),('电梯维护','PUBLISHED',now-timedelta(days=1)),('草稿','DRAFT',now)]:
            ContentPost.objects.create(title=title,status=status,published_at=stamp,created_by_admin_id=self.admin.pk,doc={})
        self.assertEqual([r['title'] for r in query_skill(self.user,'public_info',action='recent')],['道路维修','电梯维护'])
        count=ContentPost.objects.count()
        for kw in [{'action':'delete'},{'limit':21}]:
            with self.assertRaisesRegex(ValueError,'SKILL_INPUT_INVALID'): query_skill(self.user,'public_info',**kw)
        with self.assertRaisesRegex(ValueError,'SKILL_NOT_ALLOWED'): query_skill(self.user,'admin_audits')
        self.assertEqual(ContentPost.objects.count(),count)
    def test_tc_int_441_intro_empty_no_vector(self):
        """US-422/423 AC-446-01 AC-447-02."""
        with patch('apps.cyber.providers.embed',side_effect=AssertionError('no vector allowed')):
            q=self.ask('什么是赛博'); events=self.process_and_stream(q)
        intro = ''.join(e['data'].get('text','') for e in events)
        self.assertIn('我是赛博宇宙', intro)
        self.assertNotRegex(intro, '不代表|仅供参考|AI 助手')
        self.assertEqual(events[-1]['type'],'done')
    def test_tc_int_460_greeting_direct_channel_skips_retrieval(self):
        """问候直出跳过意图模型与检索，审核后发布正文。"""
        def greeting(messages,*,budget):
            budget.consume('llm')
            self.assertIn('你是“赛博宇宙”', messages[0]['content'])
            self.assertNotIn('不代表业委会', messages[0]['content'])
            yield '你好，我是赛博宇宙，可以帮你查小区公告、财务公开和业委会决议。'
        with patch('apps.cyber.providers.chat_stream',side_effect=greeting),patch('apps.cyber.providers.chat',side_effect=AssertionError('greeting must not call classifier')),patch('apps.cyber.providers.embed',side_effect=AssertionError('greeting must not retrieve')):
            q=self.ask('你好');events=self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual((q.state,q.outcome),('COMPLETE','ANSWERED'))
        self.assertEqual(events[-1]['type'],'done')
        running=[e['data']['stage'] for e in events if e['type']=='process' and e['data'].get('kind')=='stage' and e['data']['status']=='RUNNING']
        self.assertEqual(running,['route','plan','review'])
        self.assertFalse(any(event['type']=='draft' for event in events))
        delta=next(index for index,event in enumerate(events) if event['type']=='delta')
        review=next(index for index,event in enumerate(events) if event['type']=='process' and event['data'].get('stage')=='review' and event['data']['status']=='RUNNING')
        self.assertLess(review,delta)
    def test_tc_int_461_route_reasoning_is_private(self):
        """意图识别只展示系统进度。"""
        base=journey_helpers.providers.chat_stream
        def streaming(messages,*,budget):
            if 'evidence_packet' in messages[1]['content']:
                yield from base(messages,budget=budget);return
            sink=journey_helpers.providers.current_reasoning.get()
            if sink: sink('先判断问题属于哪一类。')
            yield journey_helpers.providers.chat(messages)
        with patch('apps.cyber.providers.chat_stream',side_effect=streaming):
            q=self.ask('帮我理一理');events=self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.state,'COMPLETE')
        self.assertNotIn('先判断问题属于哪一类。',[event['data'].get('text') for event in events if event['type']=='thinking'])
    def test_tc_int_442_origin_expiry_cross_user_session(self):
        """US-424/430 AC-448-02 AC-454-01/02."""
        s=CyberSession.objects.create(user=self.user)
        origin=CyberQuestion.objects.create(user=self.user,session=s,question='secret origin',notice_version='test',client_request_id=uuid.uuid4(),state='COMPLETE')
        derived=CyberQuestion.objects.create(user=self.user,session=s,question='derived',notice_version='test',client_request_id=uuid.uuid4(),state='COMPLETE',context={'origin_question_ids':[str(origin.pk)]})
        CyberEvent.objects.create(question=derived,seq=1,type='delta',payload={'text':'derived secret'})
        CyberQuestion.all_objects.filter(pk=origin.pk).update(expires_at=timezone.now())
        self.assertEqual(load_context(self.user,s.pk)['turns'],[])
        other,_=self.make_resident(self.membership.unit)
        self.assertEqual(load_context(other,s.pk),{})
        new=CyberSession.objects.create(user=self.user)
        self.assertEqual(load_context(self.user,new.pk)['turns'],[])
        call_command('cleanup_cyber',verbosity=0)
        self.assertFalse(CyberQuestion.all_objects.filter(pk=origin.pk).exists())
    def test_tc_int_443_completed_lease_guard_and_empty_sessions(self):
        """US-427/430 AC-451-02 AC-454-01."""
        q=self.ask('什么是赛博'); self.process_and_stream(q)
        CyberJob.objects.filter(kind='QUESTION',object_id=str(q.pk)).update(state='RUNNING',attempts=2,lease_until=timezone.now()-timedelta(seconds=1))
        claim_job('QUESTION'); q.refresh_from_db()
        self.assertEqual(q.state,'COMPLETE'); self.assertEqual(q.events.filter(type='done').count(),1)
        fresh=CyberSession.objects.create(user=self.user); old=CyberSession.objects.create(user=self.user)
        CyberSession.objects.filter(pk=old.pk).update(created_at=timezone.now()-timedelta(days=180,seconds=1))
        call_command('cleanup_cyber',verbosity=0)
        self.assertTrue(CyberSession.objects.filter(pk=fresh.pk).exists()); self.assertFalse(CyberSession.objects.filter(pk=old.pk).exists())

    def test_tc_int_444_real_graph_stage_order_and_trace(self):
        """US-426/429 AC-450-01 AC-453-01: actual graph persisted stages precede delta."""
        q=self.ask('什么是赛博'); events=self.process_and_stream(q)
        stages=[(e['data']['stage'],e['data']['status']) for e in events if e['type']=='process' and e['data'].get('kind')=='stage']
        # 自介不需要证据，检索阶段按需跳过。
        self.assertEqual(stages,[(stage,status) for stage in ['route','plan','expert','fuse','review'] for status in ['RUNNING','COMPLETE']])
        self.assertLess(next(i for i,e in enumerate(events) if e['type']=='process'),next(i for i,e in enumerate(events) if e['type']=='delta'))
        self.assertEqual(sum(e['type']=='done' for e in events),1)
        traces=list(q.traces.values('stage','expert','tool','hit_count','elapsed_ms','model','prompt_version','error_code'))
        self.assertTrue(traces); self.assertTrue(all(len(t)==8 for t in traces))
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{q.pk}',token=self.token).status_code,403)
    def test_tc_int_445_rag_dedup_and_revoked_context(self):
        """US-423/424 AC-447-01/02 AC-448-01: valid revision and origin sources."""
        from apps.cyber.models import CyberChunk
        from apps.cyber.rag import search
        doc=self.seed_case('历史案件事实')
        chunk=doc.chunks.first()
        CyberChunk.objects.create(document=doc,revision=chunk.revision,chunk_no=99,text=chunk.text,locator=chunk.locator,embedding=chunk.embedding,dimension=chunk.dimension,model_fingerprint=chunk.model_fingerprint)
        self.assertEqual(len(search('历史案件',kind='CASE')),1)
        q=self.ask('案件历史'); events=self.process_and_stream(q)
        q.refresh_from_db(); self.assertTrue(load_context(self.user,q.session_id)['entities'])
        from apps.cyber.routing import route
        from apps.cyber.contracts import Budget
        import time
        context=load_context(self.user,q.session_id)
        self.assertEqual(route('那后来呢',context,Budget(time.monotonic()+5)).actions[0].action,'followup')
        doc.active=False; doc.save()
        self.assertEqual(load_context(self.user,q.session_id)['turns'],[])
        response=self.api('get',f'/cyber/inquiries/{q.pk}/response',token=self.token)
        payload=b''.join(response.streaming_content).decode()
        self.assertIn('SOURCE_REVOKED',payload); self.assertNotIn('"type": "delta"',payload)
    def test_tc_int_446_business_revocation_and_auth_stream(self):
        """US-421/424 AC-445-01 AC-456-01: revoked business or identity cannot replay."""
        from apps.content.models import ContentPost
        post=ContentPost.objects.create(title='维修安排',status='PUBLISHED',published_at=timezone.now(),created_by_admin_id=self.admin.pk,doc={})
        q=self.ask('最近公开通知'); self.process_and_stream(q)
        other,token=self.make_resident(self.membership.unit)
        self.assertEqual(self.api('get',f'/cyber/inquiries/{q.pk}/response',token=token).status_code,404)
        self.assertEqual(self.api('get',f'/cyber/meditations/{q.session_id}',token=token).status_code,404)
        post.status='DRAFT'; post.save()
        response=self.api('get',f'/cyber/inquiries/{q.pk}/response',token=self.token)
        self.assertIn('SOURCE_REVOKED',b''.join(response.streaming_content).decode())
        self.membership.ended_at=timezone.now(); self.membership.save()
        self.assertEqual(self.api('get',f'/cyber/inquiries/{q.pk}/response',token=self.token).status_code,403)
    def test_tc_int_447_persistent_budget_across_attempt(self):
        """US-427 AC-451-01/02: persisted zero balance forbids new provider on lease attempt2."""
        from apps.cyber.jobs import execute_job
        self.seed_case('未知案件尚未判决')
        q=self.ask('未知案件'); CyberQuestion.objects.filter(pk=q.pk).update(budget={'llm':12,'tools':8,'parallel':2,'deadline':90,'llm_remaining':0})
        job=CyberJob.objects.get(kind='QUESTION',object_id=str(q.pk)); job.attempts=1; job.save()
        def charged_chat(messages):
            from apps.cyber.contracts import current_budget
            current_budget.get().consume('llm')
            raise AssertionError('provider called after exhausted persisted budget')
        with patch('apps.cyber.providers.chat',side_effect=charged_chat), patch('apps.cyber.privacy.chat',side_effect=charged_chat):
            leased=claim_job('QUESTION'); self.assertEqual(leased.attempts,2); execute_job(leased.pk)
        q.refresh_from_db(); self.assertEqual(q.state,'FAILED')
        self.assertEqual(q.events.filter(type='error').get().payload['code'],'BUDGET_EXHAUSTED')
        self.assertFalse(q.events.filter(type__in=["draft", "delta", "revision"]).exists())
        self.assertEqual(q.events.filter(type='done').count(),0)
    def test_tc_int_448_composite_intro_and_partial_evidence(self):
        """US-422/425 AC-446-02 AC-449-01/02: truthful composite and partial output."""
        import json
        def plan(actions): return json.dumps({'actions':[{'action':a,'domain':d,'query':'案件','confidence':1} for a,d in actions]})
        original=__import__('apps.cyber.providers',fromlist=['chat']).chat
        def classified(messages):
            if messages[0]['content'].startswith('只输出JSON'): return plan([('selfintro','identity'),('case','CASE')])
            return original(messages)
        with patch('apps.cyber.providers.chat',side_effect=classified):
            q=self.ask('介绍你并说案件进展'); events=self.process_and_stream(q)
        text=''.join(e['data'].get('text','') for e in events)
        self.assertIn('我是赛博',text); self.assertNotIn('未找到匹配材料',text)
        self.risk(q); self.seed_case('案件事实'); self.upload_doc('法律规定',kind='LAW')
        def partial(messages):
            if messages[0]['content'].startswith('只输出JSON'): return plan([('case','CASE'),('legal','LAW')])
            if messages[0]['content'].startswith('你是legal'):
                from apps.cyber.providers import ProviderError
                raise ProviderError('secret exception not for trace')
            return original(messages)
        with patch('apps.cyber.providers.chat',side_effect=partial):
            q=self.ask('案件与法律'); events=self.process_and_stream(q)
        q.refresh_from_db(); self.assertEqual(q.outcome,'PARTIAL_FAILURE')
        self.assertIn('生成失败',''.join(e['data'].get('text','') for e in events))
        self.assertNotIn('secret exception',str(list(q.traces.values())))
    def test_tc_int_449_privacy_reject_once(self):
        """US-426 AC-450-02: real graph privacy failure never emits candidate."""
        q=self.ask('什么是赛博')
        with patch('apps.cyber.privacy.chat',return_value='{"complete":false,"entities":[]}'):
            events=self.process_and_stream(q)
        self.assertEqual(sum(e['type']=='error' for e in events),1)
        self.assertFalse(any(e['type'] in ['delta','done'] for e in events))

    def seed_case(self,text):
        import struct
        from apps.cyber.models import CyberDocument,CyberChunk
        doc=CyberDocument.objects.create(title='案件资料',kind='CASE',active=True,state='READY')
        CyberChunk.objects.create(document=doc,revision=1,chunk_no=0,text=text,locator='page:1',embedding=struct.pack('<ff',1.,0.),dimension=2,model_fingerprint='test')
        return doc

    def test_tc_int_450_partial_failure_distinct_from_no_evidence(self):
        """US-420/425 AC-444-01 AC-449-02: one expert fails, another has no evidence."""
        import json
        from apps.cyber import providers
        self.seed_case('案件事实')
        original=providers.chat
        def classifier(messages):
            if messages[0]['content'].startswith('只输出JSON'): return json.dumps({'actions':[{'action':'case','domain':'CASE','query':'案件'},{'action':'legal','domain':'LAW','query':'法律'}]})
            return original(messages)
        with patch('apps.cyber.providers.chat',side_effect=classifier), patch('apps.cyber.providers.embed',side_effect=providers.ProviderError('private raw exception')):
            q=self.ask('案件与法律'); events=self.process_and_stream(q)
        q.refresh_from_db(); self.assertEqual(q.outcome,'PARTIAL_FAILURE')
        text=''.join(e['data'].get('text','') for e in events)
        self.assertIn('查询失败',text); self.assertIn('未找到匹配材料',text)
        self.assertNotIn('private raw',str(list(q.traces.values())))
    def test_tc_int_451_risk_failure_preserves_frontend_completion(self):
        """US-428 AC-452-02."""
        from apps.cyber.jobs import execute_job
        q=self.ask('什么是赛博'); self.process_and_stream(q)
        with patch('apps.cyber.audit.chat',side_effect=ValueError('offline failure')):
            risk=claim_job('RISK'); execute_job(risk.pk)
        q.refresh_from_db(); self.assertEqual(q.state,'COMPLETE')
        self.assertEqual(CyberRisk.objects.get(question=q).state,'FAILED')
        self.assertEqual(q.events.filter(type='done').count(),1)
    def test_tc_int_452_revoked_during_generation_no_delta(self):
        """US-423 AC-447-02: source revoked by concurrent external callback before final gate."""
        doc=self.seed_case('案件事实')
        from apps.cyber import providers
        original=providers.chat_stream
        def revoke(messages,*,budget):
            yield from original(messages,budget=budget)
            doc.active=False; doc.save()
        with patch('apps.cyber.providers.chat_stream',side_effect=revoke):
            q=self.ask('案件'); events=self.process_and_stream(q)
        self.assertEqual(q.events.filter(type='delta').count(),0)
        self.assertEqual(events[-1]['data']['code'],'SOURCE_REVOKED')
    def test_tc_int_453_cancel_during_provider_stops_further_calls(self):
        """US-427 AC-451-02: real API cancellation inside first provider prevents further expert calls."""
        from apps.cyber import providers
        self.seed_case('案件事实')
        calls=[]
        def cancel_stream(messages,*,budget):
            calls.append(messages)
            self.assertEqual(self.api('post',f'/cyber/inquiries/{q.pk}/disconnect',token=self.token).status_code,200)
            budget.check()
            yield 'must never publish'
        q=self.ask('案件')
        with patch('apps.cyber.providers.chat_stream',side_effect=cancel_stream): events=self.process_and_stream(q)
        q.refresh_from_db(); self.assertEqual(q.state,'CANCELLED')
        self.assertEqual(len(calls),1); self.assertEqual(q.events.filter(type='delta').count(),0)
        self.assertEqual(sum(e['type']=='error' for e in events),1)
    def test_tc_int_454_expert_labels_are_user_facing_chinese(self):
        """US-425/431 AC-449-02 AC-455-01: no internal expert ids in no-evidence sections."""
        import json
        from apps.cyber import providers
        original=providers.chat
        def classify(messages):
            if messages[0]['content'].startswith('只输出JSON'): return json.dumps({'actions':[{'action':'knowledge','domain':'GENERAL','query':'小区历史'},{'action':'case','domain':'CASE','query':'案件'},{'action':'legal','domain':'LAW','query':'法律'}]})
            return original(messages)
        with patch('apps.cyber.providers.chat',side_effect=classify):
            q=self.ask('小区历史案件法律');events=self.process_and_stream(q)
        text=''.join(e['data'].get('text','') for e in events)
        for internal in ['community：','case：','legal：']: self.assertNotIn(internal,text)
        for label in ['小区信息：','案件：','法律：']: self.assertIn(label,text)

    def test_rag_selects_best_chunk_at_each_locator(self):
        import struct
        from apps.cyber.rag import search

        doc = self.seed_case('无关段落')
        first = doc.chunks.get()
        first.embedding = struct.pack('<ff', 0., 1.)
        first.save()
        doc.chunks.create(
            revision=1, chunk_no=1, text='电梯合同关键条款', locator=first.locator,
            embedding=struct.pack('<ff', 1., 0.), dimension=2, model_fingerprint='test',
        )
        self.assertEqual([hit.text for hit in search('电梯合同', kind='CASE')], ['电梯合同关键条款'])

    def test_case_date_range_filters_citations_and_undated_material(self):
        import json
        from datetime import date
        from apps.cyber import providers

        old = self.seed_case('案件旧材料')
        old.source_date = date(2024, 1, 1)
        old.save()
        self.seed_case('案件未标日期材料')
        current = self.seed_case('案件当期材料')
        current.source_date = date(2026, 1, 1)
        current.save()
        original = providers.chat

        def classify(messages):
            if messages[0]['content'].startswith('只输出JSON'):
                return json.dumps({'actions': [{'action': 'case', 'domain': 'CASE', 'query': '案件',
                                                'time': {'start': '2026-01-01', 'end': '2026-12-31'}}]})
            return original(messages)

        with patch('apps.cyber.providers.chat', side_effect=classify):
            events = self.process_and_stream(self.ask('2026年案件进展'))
        self.assertEqual(events[-1]['data']['outcome'], 'ANSWERED')
        sources = next(event['data']['sources'] for event in events if event['type'] == 'sources')
        self.assertEqual([source['source_id'] for source in sources], [f'{current.pk}:1'])

    def test_only_followup_inherits_retention_of_its_actual_origin(self):
        self.seed_case('案件材料')
        origin = self.ask('案件')
        self.process_and_stream(origin)
        self.risk(origin)
        expires = timezone.now() + timedelta(days=1)
        CyberQuestion.objects.filter(pk=origin.pk).update(expires_at=expires)

        def submit(question):
            response = self.api('post', '/cyber/inquiries', {
                'meditation_id': str(origin.session_id), 'inquiry': question, 'client_request_id': str(uuid.uuid4())
            }, token=self.token)
            self.assertEqual(response.status_code, 201)
            turn = CyberQuestion.objects.get(pk=response.data['id'])
            self.process_and_stream(turn)
            self.risk(turn)
            turn.refresh_from_db()
            return turn

        followup = submit('那后来呢')
        independent = submit('你是谁')
        self.assertEqual(followup.expires_at, expires)
        self.assertEqual(followup.context['origin_question_ids'], [str(origin.pk)])
        self.assertGreater(independent.expires_at, expires)
        self.assertEqual(independent.context['origin_question_ids'], [])
        CyberQuestion.all_objects.filter(pk=origin.pk).update(expires_at=timezone.now())
        response = self.api('get', f'/cyber/meditations/{origin.session_id}', token=self.token)
        messages = {turn['id']: turn for turn in response.data['rounds']}
        self.assertTrue(messages[str(followup.pk)]['unavailable'])
        self.assertIn('我是赛博', messages[str(independent.pk)]['text'])

    def test_routing_outage_and_budget_use_distinct_terminal_errors(self):
        from apps.cyber.providers import ProviderError

        for failure, code, message in [
            (ProviderError('PROVIDER_NOT_CONFIGURED'), 'PROVIDER_NOT_CONFIGURED', '模型服务尚未配置完整'),
            (ValueError('BUDGET_EXHAUSTED'), 'BUDGET_EXHAUSTED', '达到处理上限'),
        ]:
            with self.subTest(code=code):
                question = self.ask('请分析上周事项')
                with patch('apps.cyber.providers.chat', side_effect=failure):
                    events = self.process_and_stream(question)
                self.assertEqual(events[-1]['type'], 'error')
                self.assertEqual(events[-1]['data']['code'], code)
                self.assertIn(message, events[-1]['data']['message'])
                self.assertFalse(any(event['type'] in ('delta', 'done') for event in events))

    def test_session_pages_same_timestamp_without_overlapping(self):
        session = CyberSession.objects.create(user=self.user)
        turns = [
            CyberQuestion.objects.create(user=self.user, session=session, question=f'问题{i}', client_request_id=uuid.uuid4())
            for i in range(3)
        ]
        CyberQuestion.objects.filter(session=session).update(created_at=timezone.now())
        url = f'/cyber/meditations/{session.pk}'
        first = self.api('get', url + '?limit=2', token=self.token)
        self.assertEqual(first.status_code, 200)
        second = self.api('get', url + '?limit=2&before=' + first.data['next_before'], token=self.token)
        self.assertEqual(second.status_code, 200)
        expected = sorted((str(turn.pk) for turn in turns), reverse=True)
        self.assertEqual([row['id'] for row in first.data['rounds'] + second.data['rounds']], expected)
        self.assertIsNone(second.data['next_before'])

    def test_incomplete_privacy_has_specific_trace_and_no_answer(self):
        question = self.ask('什么是赛博')
        with patch('apps.cyber.privacy.chat', return_value='{"complete":false,"entities":[]}'):
            events = self.process_and_stream(question)
        question.refresh_from_db()
        self.assertEqual(question.state, 'FAILED')
        self.assertIsNone(question.outcome)
        self.assertEqual(events[-1]['data']['code'], 'PRIVACY_DISCOVERY_INCOMPLETE')
        # 增量先于复核下发；复核未通过时不得出现 done，已下发内容由 error 覆盖。
        self.assertEqual(question.events.filter(type='done').count(), 0)
        diagnostics = list(question.traces.filter(tool__in=['privacy_discovery', 'privacy_retry']))
        self.assertEqual(len(diagnostics), 2)
        self.assertTrue(all(trace.stage == 'review' and trace.error_code == 'PRIVACY_DISCOVERY_INCOMPLETE' for trace in diagnostics))
        final = question.traces.filter(tool__isnull=True).last()
        self.assertEqual(final.stage, 'review')
        self.assertEqual(final.error_code, 'PRIVACY_DISCOVERY_INCOMPLETE')

    def test_privacy_retry_recovers_without_bypassing_final_gate(self):
        question = self.ask('什么是赛博')
        with patch('apps.cyber.privacy.chat', side_effect=[
            '{"complete":false,"entities":[]}',
            '{"complete":true,"entities":[]}',
            '{"safe":true}',
        ]) as model:
            events = self.process_and_stream(question)
        self.assertEqual(events[-1]['type'], 'done')
        self.assertEqual(model.call_count, 2)  # 隐私识别失败一次+重试成功一次；普通查询跳过事实复审。
        self.assertTrue(question.traces.filter(tool='privacy_retry', error_code__isnull=True).exists())

    def test_generation_failure_keeps_specific_code_and_never_emits_partial_text(self):
        from apps.cyber import providers
        self.seed_case('案件材料')
        question = self.ask('案件')
        def broken_stream(*args, **kwargs):
            yield '未经审核的原始文本'
            raise providers.ProviderError('PROVIDER_READ_TIMEOUT')
        with patch('apps.cyber.providers.chat_stream', side_effect=broken_stream):
            events = self.process_and_stream(question)
        self.assertEqual(events[-1]['data']['code'], 'PROVIDER_READ_TIMEOUT')
        self.assertFalse(any(event['type'] in ('delta', 'done') for event in events))

    def test_missed_source_entity_is_anonymized_before_sse_output(self):
        self.seed_case('案件材料：张伟尚未判决')
        question = self.ask('案件')
        def private_stream(messages,*,budget):
            from tests.cyber_contract_helpers import response
            budget.consume('llm');yield response(messages,'张伟尚未判决')
        with patch('apps.cyber.providers.chat_stream', side_effect=private_stream), patch(
            'apps.cyber.privacy.chat', side_effect=[
                '{"complete":true,"entities":["张伟"]}',
                '{"safe":true}',
            ]
        ):
            events = self.process_and_stream(question)
        self.assertEqual(events[-1]['type'], 'done')
        text = ''.join(event['data']['text'] for event in events if event['type'] == 'delta')
        self.assertNotIn('张伟', str(events))
        revisions = [event['data']['text'] for event in events if event['type'] == 'revision']
        final = revisions[-1] if revisions else text
        self.assertNotIn('张伟', final)
        self.assertIn('张某', final)
