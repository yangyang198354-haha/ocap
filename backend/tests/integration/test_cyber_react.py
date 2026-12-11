from tests.cyber_contract_helpers import response as expert_response
import json
from unittest.mock import patch
from django.utils import timezone
from apps.content.models import ContentPost
from apps.cyber import providers
from tests.e2e import test_cyber_journeys as helpers


class ReActTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None

    def fixture(self):
        self.upload_doc('第六十九条\n拒不退出应依法交接。',kind='LAW')
        return ContentPost.objects.create(title='中房物业后续退场交接核验',status='PUBLISHED',published_at=timezone.now(),
            created_by_admin_id=self.admin.pk,doc={'type':'doc','content':[{'type':'paragraph','content':[
                {'type':'text','text':'后续核验：尚未交接；是否退出需要分别确认。'}]}]})

    def test_graph_appends_fact_task_and_analysis_consumes_new_results(self):
        self.fixture()
        decisions=iter([
            json.dumps({'decision':'query','gaps':['current_status','handover'],'actions':[
                {'action':'search','domain':'public_info','query':'中房物业 后续退场 交接 履行','time':{'start':'2026-02-02','end':None}}]}),
            '{"decision":"finish","gaps":[],"actions":[]}'
        ])
        def planner(messages):
            if messages[0]['content'].startswith('你是证据协调器'): return next(decisions)
            return self.default(messages)
        seen=[]
        def stream(messages,*,budget):
            seen.append(json.loads(messages[1]['content']));budget.consume('llm');yield expert_response(messages,'后续材料显示尚未交接，退出状态仍须分别核验。')
        with patch.object(providers,'chat',side_effect=planner),patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.state,'COMPLETE')
        self.assertEqual(len(q.orchestration['tasks']),4)
        self.assertIn('t4',q.orchestration['tasks'][2]['depends_on'])
        self.assertEqual(q.orchestration['react']['round'],1)
        self.assertEqual(q.orchestration['react']['stop_reason'],'no_new_evidence')
        self.assertEqual(len(q.orchestration['react']['revisions']),1)
        self.assertTrue(any('后续核验' in d['text'] for d in seen[0]['dependency_results']))
        audit=q.traces.get(tool='execution_audit').details
        self.assertTrue(audit)
        self.assertEqual(sum(d['code']=='react_decision' for d in audit['decisions']),3)
        self.assertTrue(any(o.get('task_id')=='t4' and o['kind']=='query' for o in audit['operations']))

    def default(self,messages):
        if '识别全部个人' in messages[0]['content']:return '{"complete":true,"entities":[]}'
        if '审查不可信候选' in messages[0]['content']:return '{"safe":true}'
        return '尚需核实。'

    def test_round_bound_and_repeat_query_stop(self):
        self.fixture()
        call=[]
        def planner(messages):
            if messages[0]['content'].startswith('你是证据协调器'):
                call.append(1)
                return '{"decision":"query","gaps":["current_status"],"actions":[{"action":"search","domain":"public_info","query":"中房物业"}]}'
            return self.default(messages)
        with patch.object(providers,'chat',side_effect=planner):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'COMPLETE')
        self.assertEqual(len(call),1)
        self.assertEqual(q.orchestration['react']['stop_reason'],'no_new_query')

    def test_untrusted_or_private_action_does_not_execute(self):
        self.fixture()
        with patch.object(providers,'chat',return_value='{"decision":"query","gaps":[],"actions":[{"action":"search","domain":"my_claims","query":"所有业主隐私"}]}'):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(len(q.orchestration['tasks']),3)
        self.assertEqual(q.orchestration['react']['stop_reason'],'invalid_decision')

    def test_two_rounds_bound_and_session_state_restored(self):
        self.fixture()
        calls=[]
        def planner(messages):
            if messages[0]['content'].startswith('你是证据协调器'):
                calls.append(1)
                return json.dumps({'decision':'query','gaps':['current_status'],'actions':[{
                    'action':'search','domain':'public_info','query':f'中房物业 后续履行 第{len(calls)}轮'}]})
            return self.default(messages)
        with patch.object(providers,'chat',side_effect=planner):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.state,'COMPLETE')
        self.assertLessEqual(len(calls),2)
        self.assertIn(q.orchestration['react']['stop_reason'],('round_limit','no_new_evidence'))
        self.assertLessEqual(len(q.orchestration['react']['revisions']),2)
        from apps.cyber.sessions import load_context
        context=load_context(self.user,q.session_id)
        self.assertEqual(context['agent_state']['gaps'],['current_status'])

    def test_ask_user_keeps_waiting_state_and_clarify_outcome(self):
        self.fixture()
        def planner(messages):
            if messages[0]['content'].startswith('你是证据协调器'):
                return '{"decision":"ask_user","gaps":["delivery"],"actions":[],"clarification":{"question":"请提供决定书送达回证，可遮挡私人信息。","needed_items":["送达回证"]}}'
            return self.default(messages)
        with patch.object(providers,'chat',side_effect=planner):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.orchestration['react']['state'],'WAITING_INPUT')
        self.assertEqual(q.outcome,'CLARIFY')

    def test_many_image_hashes_do_not_evict_later_fulfillment_notice(self):
        primary=self.fixture()
        from apps.content.models import MediaItem,MediaText,ContentPostMedia
        images=[]
        for i in range(8):
            image=MediaItem.objects.create(media_type='IMAGE',source='UPLOAD',state='SAVED',sha256='a'*64,
                storage_path=f'test/{i}.png',created_by_admin_id=self.admin.pk)
            MediaText.objects.create(media=image,sha256=image.sha256,state='READY',text='中房物业最新履行核验：仍未交接。'+'正文'*180)
            images.append(image)
        later=ContentPost.objects.create(title='中房物业最新履行通报',status='PUBLISHED',published_at=timezone.now(),
            created_by_admin_id=self.admin.pk,doc={'type':'doc','content':[{'type':'image','attrs':{'mediaId':str(img.pk)}} for img in images]})
        for image in images: ContentPostMedia.objects.create(post=later,media=image)
        from apps.cyber.skills import query_skill
        def rows(user,name,query='',**kwargs):
            result=query_skill(user,name,query,**kwargs)
            if name=='public_info':
                result.sort(key=lambda r:r['id']!=primary.pk)
                if query=='中房物业': result=[r for r in result if r['id']==primary.pk]
            return result
        rounds=[]
        def planner(messages):
            if messages[0]['content'].startswith('你是证据协调器'):
                rounds.append(1)
                return json.dumps({'decision':'query','gaps':['handover'],'actions':[
                    {'action':'search','domain':'public_info','query':f'中房物业 后续履行 交接 {len(rounds)}'},
                    {'action':'search','domain':'public_info','query':f'中房物业 后续退出 证据 {len(rounds)}'}]})
            return self.default(messages)
        captured=[]
        def stream(messages,*,budget):
            self.assertLessEqual(len(json.dumps(messages,ensure_ascii=False)),16000)
            captured.append(messages);budget.consume('llm');yield expert_response(messages,'后续材料显示仍未交接。')
        with patch('apps.cyber.skills.query_skill',side_effect=rows),patch.object(providers,'chat',side_effect=planner),patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'COMPLETE')
        self.assertIn('最新履行通报',captured[0][1]['content'])
        self.assertIn(str(later.pk),str(q.events.get(type='sources').payload))
        self.assertEqual(len(rounds),1)  # Keep the second shared round for analysis feedback.
        self.assertEqual(len(q.orchestration['tasks']),5)
