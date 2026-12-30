"""US-419/427/429: deterministic unit coverage for AC-443,451,453."""
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from django.test import SimpleTestCase, tag
from django.core.exceptions import ValidationError
from apps.cyber.contracts import Budget
from apps.cyber import providers
from apps.cyber.routing import route
from apps.cyber.models import CyberTrace
@tag('unit')
class CyberV2UnitTests(SimpleTestCase):
    def test_tc_unit_440_recent_synonyms(self):
        """US-419 AC-443-01."""
        for q in ['最近公开通知','近期公开通知','最近的公开通知']:
            with patch('apps.cyber.providers.chat',side_effect=AssertionError('unnecessary classifier')):
                a=route(q,{},Budget(time.monotonic()+10)).actions[0]
            self.assertEqual((a.action,a.domain),('recent','public_info'))
    def test_tc_unit_441_unbound_followup(self):
        """US-419 AC-443-02."""
        a=route('那后来呢',{},Budget(time.monotonic()+10)).actions[0]
        self.assertEqual(a.action,'clarify'); self.assertIn('哪个案件',a.clarify)
    def test_tc_unit_442_concurrent_budget(self):
        """US-427 AC-451-01: parallel charging cannot overspend."""
        b=Budget(time.monotonic()+10,llm_remaining=3)
        def consume(_):
            try: b.consume('llm'); return 1
            except ValueError as e: self.assertEqual(str(e),'BUDGET_EXHAUSTED'); return 0
        with ThreadPoolExecutor(max_workers=8) as pool: self.assertEqual(sum(pool.map(consume,range(30))),3)
        self.assertEqual(b.llm_remaining,0)
    def test_tc_unit_443_cancel_stops_new_charges(self):
        """US-427 AC-451-02."""
        for b,code in [(Budget(time.monotonic()+10,cancelled=True),'CANCELLED'),(Budget(0),'DEADLINE_EXCEEDED')]:
            with self.assertRaisesRegex(ValueError,code): b.consume('llm')
            self.assertEqual(b.llm_remaining,12)
    def test_tc_unit_444_trace_numeric_whitelist(self):
        """US-429 AC-453-02: reject raw text, bool and nonfinite metrics before DB."""
        for metrics in [[{'cosine':float('nan'),'coverage':0}], [{'cosine':True,'coverage':0}], [{'cosine':0,'coverage':float('inf')}], [{'raw':'secret'}], [{'cosine':0,'coverage':0}]*6]:
            with self.assertRaisesRegex(ValidationError,'INVALID_TRACE_METRICS'): CyberTrace(metrics=metrics).save()
    def test_tc_unit_445_real_provider_stream_ignores_reasoning(self):
        """US-426 AC-450-02: exercise real SSE parser, only network Session/DNS substituted."""
        import json
        from unittest.mock import MagicMock
        from apps.cyber import providers
        session=MagicMock(); response=session.__enter__.return_value.post.return_value.__enter__.return_value
        response.status_code=200
        response.iter_lines.return_value=iter([b'data: '+json.dumps({'choices':[{'delta':{'reasoning_content':'PRIVATE COT','content':'safe'}}]}).encode(),b'data: [DONE]'])
        cfg={'base_url':'https://example.com','api_key':'fixture-only','model':'test'}
        with patch.object(providers,'provider_config',return_value=cfg), patch.object(providers,'get_provider_config',return_value={'hosts':'example.com'}), patch.object(providers.socket,'getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]), patch.object(providers.requests,'Session',return_value=session):
            b=Budget(time.monotonic()+10)
            text=''.join(providers.chat_stream([{'role':'user','content':'test'}],budget=b))
        self.assertEqual(text,'safe'); self.assertNotIn('PRIVATE',text); self.assertEqual(b.llm_remaining,11)
        self.assertIs(session.__enter__.return_value.post.call_args.kwargs['json']['stream'],True)
        self.assertIs(session.__enter__.return_value.post.call_args.kwargs['allow_redirects'],False)
    def test_tc_unit_446_reasoning_bypass_keeps_answer_text(self):
        """思考内容只通过 current_reasoning 旁路展示，正文仍由 chat_stream 返回。"""
        import json
        from unittest.mock import MagicMock
        from apps.cyber import providers
        session=MagicMock(); response=session.__enter__.return_value.post.return_value.__enter__.return_value
        response.status_code=200
        response.iter_lines.return_value=iter([
            b'data: '+json.dumps({'choices':[{'delta':{'reasoning_content':'先核对材料'}}]}).encode(),
            b'data: '+json.dumps({'choices':[{'delta':{'content':'正文一'}}]}).encode(),
            b'data: [DONE]'])
        cfg={'base_url':'https://example.com','api_key':'fixture-only','model':'test'}
        seen=[]
        token=providers.current_reasoning.set(seen.append)
        try:
            with patch.object(providers,'provider_config',return_value=cfg), patch.object(providers,'get_provider_config',return_value={'hosts':'example.com'}), patch.object(providers.socket,'getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]), patch.object(providers.requests,'Session',return_value=session):
                text=''.join(providers.chat_stream([{'role':'user','content':'test'}],budget=Budget(time.monotonic()+10)))
        finally:
            providers.current_reasoning.reset(token)
        self.assertEqual(text,'正文一'); self.assertEqual(seen,['先核对材料'])
    def test_tc_unit_447_deepseek_stream_enables_thinking(self):
        """正文流式请求启用思考，便于前端展示脱敏后的思考过程。"""
        from apps.cyber import conf, providers
        with patch.object(providers,'provider_config',return_value={'base_url':conf.DEEPSEEK_BASE_URL,'api_key':'fixture','model':'deepseek-flash'}), \
             patch.object(providers,'_stream_request',return_value=iter([])) as request:
            list(providers.chat_stream([{'role':'user','content':'问题'}],budget=Budget(time.monotonic()+10)))
        self.assertEqual(request.call_args.args[2]['thinking'],{'type':'enabled'})
    def test_fast_stream_only_disables_thinking_on_known_models(self):
        from apps.cyber import conf
        token = providers.fast_response.set(True)
        try:
            for url, model, expected in [
                (conf.DEEPSEEK_BASE_URL, 'deepseek-flash', {'type':'disabled'}),
                (conf.ARK_BASE_URL, 'doubao-seed-2-1-pro-260915', {'type':'disabled'}),
                (conf.ARK_BASE_URL, 'other-model', None),
                ('https://example.invalid', 'custom', None),
            ]:
                with patch.object(providers, 'provider_config', return_value={'base_url':url, 'model':model}), \
                        patch.object(providers, '_request', return_value=[]) as request:
                    list(providers.chat_stream([], budget=Budget(time.monotonic()+10)))
                    self.assertEqual(request.call_args.args[2].get('thinking'), expected)
        finally:
            providers.fast_response.reset(token)

    def test_tc_unit_448_skill_definitions_cached_by_mtime(self):
        """技能定义只按文件版本读取一次，避免每个任务重复解析。"""
        from pathlib import Path
        from apps.cyber import skill_registry
        first=skill_registry.load_skills()
        with patch.object(Path,'read_bytes',side_effect=AssertionError('cached skills must not reread')):
            second=skill_registry.load_skills()
        self.assertIs(first,second)
    def test_tc_unit_449_month_expression_and_followup_route(self):
        from datetime import date
        from apps.cyber.temporal import relative_range
        self.assertEqual(relative_range('4月初换届',date(2026,12,9)),{'start':'2026-04-01','end':'2026-04-10'})
        context={'turns':[{'question':'上一轮'}],'actions':[{'domain':'public_info'}]}
        with patch('apps.cyber.providers.chat',return_value='{"actions":[{"action":"search","domain":"public_info","query":"名单","confidence":0.5,"entities":[],"time":null,"clarify":null}]}'):
            plan=route('4月初换届小组成立的时候名单不是这些，看一下是什么原因',context,Budget(time.monotonic()+10))
        self.assertEqual((plan.actions[0].action,plan.actions[0].domain),('search','public_info'))
        self.assertTrue(plan.actions[0].time['start'].endswith('-04-01'))
    def test_tc_unit_450_low_confidence_falls_back_to_previous_domain(self):
        context={'turns':[{'question':'上一轮'}],'actions':[{'domain':'public_info'}]}
        with patch('apps.cyber.providers.chat',return_value='{"actions":[{"action":"search","domain":"public_info","query":"随便问问","confidence":0.5,"entities":[],"time":null,"clarify":null}]}'):
            plan=route('随便问问',context,Budget(time.monotonic()+10))
        self.assertEqual((plan.actions[0].action,plan.actions[0].domain),('search','public_info'))
    def test_tc_unit_451_intent_based_retrieval_routing(self):
        """信息咨询按类别落到对应检索库，不依赖分类器是否追问身份。"""
        cases=[('第四届业委会杨主任的联系电话是多少','search','public_info'),
               ('杨主任的联系电话是多少','search','public_info'),
               ('业委会值班通知里公布的联系电话是多少？','search','public_info'),
               ('小区停车收费规定','search','public_info'),
               ('小区公共收益收支明细','search','finance_transactions'),
               ('起诉物业公司','case','CASE'),
               ('物业合同是否合法','legal','LAW'),
               ('业主如何依法参与物业管理？','legal','LAW'),
               ('物业管理条例','legal','LAW'),
               ('业主大会怎么成立','legal','LAW'),
               ('业主大会和业主委员会指导规则','legal','LAW'),
               ('消防法','legal','LAW'),
               ('小区管理规约是什么','knowledge','GENERAL')]
        for question,action,domain in cases:
            with self.subTest(question=question),patch('apps.cyber.providers.chat',side_effect=AssertionError('intent rule must not call classifier')):
                result=route(question,{},Budget(time.monotonic()+10)).actions[0]
            self.assertEqual((result.action,result.domain),(action,domain))
    def test_tc_unit_452_context_followup_keeps_classifier(self):
        """指代历史轮次或多意图组合的追问仍由分类器处理，不被类别规则截断。"""
        context={'turns':[{'question':'上一轮'}],'entities':[]}
        for question in ['比较前面两个案件的进展','案件法律','公开法律','公开历史法律案件及本人报销']:
            with self.subTest(question=question),patch('apps.cyber.providers.chat',return_value='{"actions":[{"action":"search","domain":"public_info","query":"名单","confidence":0.9,"entities":[],"time":null,"clarify":null}]}') as model:
                plan=route(question,context,Budget(time.monotonic()+10))
            self.assertEqual(model.call_count,1)
            self.assertEqual(plan.actions[0].query,'名单')
    def test_tc_unit_453_direct_channel_skips_classifier(self):
        """问候与域外闲聊走关键词直出；小区事务咨询不得被直出规则截走。"""
        direct=['你好','您好！','hello','在吗','谢谢','辛苦了']
        for question in direct:
            with self.subTest(question=question),patch('apps.cyber.providers.chat',side_effect=AssertionError('greeting must not call classifier')):
                plan=route(question,{},Budget(time.monotonic()+10))
            self.assertTrue(plan.direct)
            self.assertEqual((plan.actions[0].action,plan.actions[0].domain),('knowledge','GENERAL'))
        for question in ['今天天气怎么样','帮我写一段python代码']:
            with self.subTest(question=question),patch('apps.cyber.providers.chat',side_effect=AssertionError('out of scope must not call classifier')):
                self.assertTrue(route(question,{},Budget(time.monotonic()+10)).direct)
        for question in ['小区电梯什么时候维修','业委会决议怎么查']:
            with self.subTest(question=question),patch('apps.cyber.providers.chat',side_effect=AssertionError('community question must stay on rules')):
                self.assertFalse(route(question,{},Budget(time.monotonic()+10)).direct)
    def test_tc_unit_454_selfintroduction_variants_skip_classifier(self):
        """自我介绍类问法直接落到身份动作，避免每次走意图模型。"""
        for question in ['你叫什么名字','你能做什么','你是机器人吗','介绍一下你自己','你是什么模型']:
            with self.subTest(question=question),patch('apps.cyber.providers.chat',side_effect=AssertionError('identity must not call classifier')):
                plan=route(question,{},Budget(time.monotonic()+10))
            self.assertEqual((plan.actions[0].action,plan.actions[0].domain),('selfintro','identity'))
    def test_tc_unit_455_route_streams_reasoning_when_sink_registered(self):
        """登记推理旁路后分类器改走流式，推理增量实时交给调用方。"""
        seen=[]
        def streaming(messages,*,budget):
            sink=providers.current_reasoning.get()
            if sink:
                sink('先判断是否属于小区事务。')
            yield '{"actions":[{"action":"knowledge","domain":"GENERAL","query":"帮我理一理"}]}'
        token=providers.current_reasoning.set(seen.append)
        try:
            with patch('apps.cyber.providers.chat_stream',side_effect=streaming),patch('apps.cyber.providers.chat',side_effect=AssertionError('must stream')):
                plan=route('帮我理一理',{},Budget(time.monotonic()+10))
        finally:
            providers.current_reasoning.reset(token)
        self.assertEqual(seen,['先判断是否属于小区事务。'])
        self.assertEqual((plan.actions[0].action,plan.actions[0].domain),('knowledge','GENERAL'))
