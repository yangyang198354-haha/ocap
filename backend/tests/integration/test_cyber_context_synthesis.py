"""Time/context/synthesis regression with real ORM, API, jobs and output gates."""
import json
import time
import uuid
from datetime import date, datetime, timezone as dt_timezone
from unittest.mock import patch
from django.test import SimpleTestCase
from apps.cyber import providers
from apps.cyber.contracts import Budget
from apps.cyber.routing import route
from apps.cyber.skills import query_skill, business_source, validate_sources
from apps.cyber.sessions import load_context
from apps.cyber.temporal import relative_range
from apps.cyber.synthesis import synthesize, should_synthesize
from apps.cyber.experts import EXPERTS
from apps.cyber.models import CyberQuestion, CyberSession, CyberEvent
from tests.e2e import test_cyber_journeys as journey_helpers


class ContextRoutingTests(SimpleTestCase):
    def test_calendar_boundaries(self):
        for text, today, expected in [
            ('去年', date(2026, 1, 1), ('2025-01-01', '2025-12-31')),
            ('上月', date(2026, 1, 1), ('2025-12-01', '2025-12-31')),
            ('今年一季度', date(2026, 12, 6), ('2026-01-01', '2026-03-31')),
            ('最近三个月', date(2024, 5, 31), ('2024-02-29', '2024-05-31')),
        ]:
            self.assertEqual(relative_range(text, today), dict(zip(('start', 'end'), expected)))
        self.assertIsNone(relative_range('2025年1月', date(2026, 1, 1)))
        self.assertIsNone(relative_range('去年和今年', date(2026, 1, 1)))
        self.assertIsNone(relative_range('2025年二月', date(2026, 1, 1)))
        self.assertIsNone(relative_range('去年以来', date(2026, 1, 1)))
        self.assertIsNone(relative_range('去年（2025年）', date(2026, 1, 1)))

    def test_router_receives_history_and_shanghai_date(self):
        origin = str(uuid.uuid4())
        context = {'turns': [{'origin_question_id': origin, 'question': '前一个案件', 'text': '历史答复'}], 'entities': []}
        answer = {'actions': [{'action': 'rewrite', 'domain': 'identity', 'origin_question_id': origin}]}
        with patch('apps.cyber.routing.timezone.now', return_value=datetime(2025, 12, 31, 16, 1, tzinfo=dt_timezone.utc)), patch.object(providers, 'chat', return_value=json.dumps(answer)) as chat:
            plan = route('简化刚才的解释', context, Budget(time.monotonic() + 10))
        payload = json.loads(chat.call_args.args[0][1]['content'])
        self.assertEqual(payload['today'], '2026-01-01')
        self.assertEqual(payload['context'], context)
        self.assertEqual(plan.actions[0].action, 'rewrite')

    def test_unknown_rewrite_origin_rejected(self):
        with patch.object(providers, 'chat', return_value=json.dumps({'actions': [{'action': 'rewrite', 'domain': 'identity', 'origin_question_id': str(uuid.uuid4())}]})):
            with self.assertRaisesMessage(ValueError,'ROUTE_UNRESOLVED'):
                route('缩短', {}, Budget(time.monotonic() + 10))

    def test_independent_question_does_not_inherit_time(self):
        with patch.object(providers, 'chat', return_value=json.dumps({'actions': [{'action': 'case', 'domain': 'CASE', 'query': '新案件'}]})):
            action = route('换个话题，新案件', {'time': {'start': '2025-01-01', 'end': '2025-12-31'}}, Budget(time.monotonic() + 10)).actions[0]
        self.assertIsNone(action.time)
        self.assertEqual(action.entities, [])

    def test_followup_inherits_unmodified_time_and_query(self):
        origin = str(uuid.uuid4())
        entity = {'label': '维修案件', 'source_id': '1:1', 'origin_question_id': origin}
        period = {'start': '2025-01-01', 'end': '2025-12-31'}
        context = {'entities': [entity], 'turns': [{'origin_question_id': origin, 'actions': [{'domain': 'CASE', 'query': '维修案件', 'time': period}]}]}
        with patch.object(providers, 'chat', return_value=json.dumps({'actions': [{'action': 'followup', 'domain': 'CASE', 'entities': [entity]}]})):
            action = route('具体进展是什么', context, Budget(time.monotonic() + 10)).actions[0]
        self.assertEqual(action.query, '维修案件')
        self.assertEqual(action.time, period)

    def test_ambiguous_followup_names_choices(self):
        entities = [{'label': name, 'source_id': f'{index}:1', 'origin_question_id': str(uuid.uuid4())} for index, name in enumerate(['电梯维修案', '物业费案'], 1)]
        action = route('那后来呢', {'entities': entities}, Budget(time.monotonic() + 10)).actions[0]
        self.assertEqual(action.action, 'clarify')
        self.assertIn('电梯维修案', action.clarify)
        self.assertIn('物业费案', action.clarify)

    def test_compare_can_bind_two_actual_historical_objects(self):
        entities = [{'label': name, 'source_id': f'{index}:1', 'origin_question_id': str(uuid.uuid4())} for index, name in enumerate(['电梯维修案', '物业费案'], 1)]
        actions = [{'action': 'followup', 'domain': 'CASE', 'query': e['label'], 'entities': [e]} for e in entities]
        with patch.object(providers, 'chat', return_value=json.dumps({'actions': actions})):
            plan = route('比较前面两个案件', {'entities': entities}, Budget(time.monotonic() + 10))
        self.assertEqual(len(plan.actions), 2)
        self.assertEqual([a.entities[0]['source_id'] for a in plan.actions], ['1:1', '2:1'])

    def test_synthesis_rejects_invented_sources_and_reserves_review_budget(self):
        evidence = [{'expert': EXPERTS['case'], 'sources': [{'source_id': '1:1'}], 'materials': [], 'error': None}]
        result = {'facts': [{'text': '虚构事实', 'sources': ['999:1']}], 'judgments': [], 'suggestions': [], 'uncertainties': []}
        with patch.object(providers, 'chat', return_value=json.dumps(result)):
            self.assertEqual(synthesize('综合', [], evidence, {}, Budget(time.monotonic() + 60)), (None, 'synthesis_fallback'))
        with patch.object(providers, 'chat', side_effect=AssertionError('must reserve review calls')):
            self.assertEqual(synthesize('综合', [], evidence, {}, Budget(time.monotonic() + 10, llm_remaining=4)), (None, 'synthesis_budget'))
        self.assertFalse(should_synthesize('分别列出', evidence))

    def test_cancelled_synthesis_makes_no_provider_call(self):
        with patch.object(providers, 'chat', side_effect=AssertionError('cancelled')):
            with self.assertRaisesRegex(ValueError, 'CANCELLED'):
                synthesize('综合', [], [], {}, Budget(time.monotonic() + 10, cancelled=True))

    def test_synthesis_receives_limitations_for_natural_disclaimer(self):
        """材料限制以结构化输入交给协调员，由模型自然表述，不拼接固定提示句。"""
        evidence = [{'expert': EXPERTS['case'], 'sources': [{'source_id': '1:1'}], 'materials': [], 'error': None}]
        result = {'facts': [{'text': '已确认事实', 'sources': ['1:1']}], 'judgments': [], 'suggestions': [],
                  'uncertainties': ['本次只采用了部分材料，仍有未覆盖事项。']}
        limitations = {'truncated_materials': ['public'], 'unresolved_gaps': ['未读取的公告全文'], 'stop_reason': 'reanalysis_limit'}
        with patch.object(providers, 'chat', return_value=json.dumps(result)) as chat:
            text, reason = synthesize('综合', [], evidence, {}, Budget(time.monotonic() + 60), limitations=limitations)
        self.assertEqual(reason, 'synthesis_complete')
        self.assertIn('本次只采用了部分材料', text)
        self.assertEqual(json.loads(chat.call_args.args[0][1]['content'])['limitations'], limitations)
        self.assertIn('limitations', chat.call_args.args[0][0]['content'])
        self.assertNotIn('消息容量有限', chat.call_args.args[0][0]['content'])


class ContextSynthesisJourneys(journey_helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention = None
    test_tc_e2e_002_no_evidence_partial_provider_failure = None
    test_tc_e2e_003_voice_cancel_risk_then_text = None
    test_tc_e2e_004_replace_delete_and_new_question = None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed = None

    def text(self, events):
        return ''.join(e['data'].get('text', '') for e in events if e['type'] == 'delta')

    def seed_case(self, text):
        import struct
        from apps.cyber.models import CyberDocument, CyberChunk
        document = CyberDocument.objects.create(title='案件资料', kind='CASE', active=True, state='READY')
        CyberChunk.objects.create(document=document, revision=1, chunk_no=0, text=text, locator='page:1', embedding=struct.pack('<ff', 1., 0.), dimension=2, model_fingerprint='test')
        return document

    def ask_in_session(self, text, session):
        response = self.api('post', '/cyber/inquiries', {'inquiry': text, 'meditation_id': str(session), 'client_request_id': str(uuid.uuid4())}, token=self.token)
        self.assertEqual(response.status_code, 201)
        return CyberQuestion.objects.get(pk=response.data['id'])

    def test_claim_time_range_and_owner_isolation(self):
        from apps.claims.models import Claim
        other, _ = self.make_resident(self.membership.unit)
        for user, day in [(self.user, '2025-01-01'), (self.user, '2025-12-31'), (self.user, '2026-01-01'), (self.user, None), (other, '2025-06-01')]:
            Claim.objects.create(submitter=user, type='REIMBURSEMENT', amount=10, reason='测试', occurred_on=day)
        rows = query_skill(self.user, 'my_claims', start=date(2025, 1, 1), end=date(2025, 12, 31))
        self.assertEqual([str(r['occurred_on']) for r in rows], ['2025-12-31', '2025-01-01'])
        self.assertEqual(validate_sources(self.user, [business_source('my_claims', row) for row in rows])[0]['kind'], 'my_claims')

    def test_finance_period_overlap_and_source_revalidation(self):
        from apps.ledger.models import LedgerReport
        for kind, year, quarter in [('YEAR', 2025, None), ('QUARTER', 2025, 1), ('QUARTER', 2025, 2), ('YEAR', 2024, None)]:
            LedgerReport.objects.create(period_type=kind, year=year, quarter=quarter, total_income=100)
        rows = query_skill(self.user, 'finance_summary', start=date(2025, 2, 1), end=date(2025, 2, 28))
        self.assertEqual({(r['year'], r['quarter']) for r in rows}, {(2025, None), (2025, 1)})
        self.assertEqual(next(r for r in rows if r['quarter'] == 1)['period_end'], '2025-03-31')
        source = business_source('finance_summary', rows[0])
        validate_sources(self.user, [source])
        legacy = {key: value for key, value in rows[0].items() if not key.startswith('period_') or key == 'period_type'}
        self.assertEqual(business_source('finance_summary', legacy), source)
        LedgerReport.objects.filter(pk=rows[0]['id']).update(stale=True)
        with self.assertRaisesRegex(ValueError, 'SOURCE_REVOKED'):
            validate_sources(self.user, [source])

    def test_real_question_applies_relative_claim_range(self):
        from apps.claims.models import Claim
        for day in ('2025-01-01', '2026-01-01'):
            Claim.objects.create(submitter=self.user, type='REIMBURSEMENT', amount=10, reason='年度记录', occurred_on=day)
        original_chat = providers.chat
        def classified(messages):
            if messages[0]['content'].startswith('只输出JSON'):
                return json.dumps({'actions': [{'action': 'search', 'domain': 'my_claims'}]})
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=classified), patch('apps.cyber.routing.timezone.now', return_value=datetime(2026, 12, 6, tzinfo=dt_timezone.utc)):
            events = self.process_and_stream(self.ask('去年我的报销'))
        self.assertIn('2025-01-01 至 2025-12-31', self.text(events))
        self.assertIn('2025-01-01', self.text(events))
        self.assertNotIn('2026-01-01', self.text(events))
        sources = next(e['data']['sources'] for e in events if e['type']=='sources')
        self.assertEqual([(r['kind'],r['source_date']) for r in sources], [('my_claims','2025-01-01')])

    def test_financial_answer_explicitly_marks_larger_report_period(self):
        from apps.ledger.models import LedgerReport
        LedgerReport.objects.create(period_type='YEAR', year=2025, total_income=100)
        original_chat = providers.chat
        def classified(messages):
            if messages[0]['content'].startswith('只输出JSON'):
                return json.dumps({'actions': [{'action': 'history', 'domain': 'finance_summary', 'time': {'start': '2025-02-01', 'end': '2025-02-28'}}]})
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=classified):
            events = self.process_and_stream(self.ask('2025年2月财务情况'))
        self.assertIn('2025-01-01 至 2025-12-31', self.text(events))
        self.assertIn('金额对应更大的报表期间', self.text(events))

    def test_time_followup_inherits_object_and_replaces_period(self):
        origin = self.ask('什么是赛博')
        self.process_and_stream(origin)
        entity = {'label': '本人记录', 'source_id': 'biz:my_claims:1:test', 'origin_question_id': str(origin.pk)}
        context = {'actions': [{'domain': 'my_claims', 'query': '', 'time': {'start': '2026-01-01', 'end': '2026-12-31'}}], 'entities': [entity]}
        with patch('apps.cyber.routing.timezone.now', return_value=datetime(2026, 12, 6, tzinfo=dt_timezone.utc)), patch.object(providers, 'chat', side_effect=AssertionError('deterministic followup')):
            action = route('那去年呢', context, Budget(time.monotonic() + 10)).actions[0]
        self.assertEqual(action.time, {'start': '2025-01-01', 'end': '2025-12-31'})
        self.assertEqual(action.entities, [entity])

    def test_rewrite_keeps_sources_and_expiry_and_rechecks_gate(self):
        self.seed_case('案件事实')
        origin = self.ask('案件事实')
        self.process_and_stream(origin)
        self.risk(origin)
        origin.refresh_from_db()
        original_chat = providers.chat
        def classified(messages):
            if messages[0]['content'].startswith('只输出JSON'):
                return json.dumps({'actions': [{'action': 'rewrite', 'domain': 'identity', 'origin_question_id': str(origin.pk)}]})
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=classified):
            rewritten = self.ask_in_session('把刚才的解释缩短', origin.session_id)
            events = self.process_and_stream(rewritten)
        rewritten.refresh_from_db()
        self.assertEqual(rewritten.state, 'COMPLETE')
        self.assertEqual(rewritten.expires_at, origin.expires_at)
        self.assertEqual(rewritten.context['source_refs'], origin.context['source_refs'])
        self.assertIn(str(origin.pk), rewritten.context['origin_question_ids'])
        self.assertTrue(self.text(events))
        self.assertTrue(any('仅改写历史答案' in msg[0]['content'] for msg in self.messages))
        self.assertTrue(load_context(self.user, origin.session_id)['turns'])

    def test_legacy_source_events_remain_revocable_in_derived_history(self):
        from apps.cyber.sessions import valid_turn
        document = self.seed_case('历史案件')
        session = CyberSession.objects.create(user=self.user)
        origin = CyberQuestion.objects.create(user=self.user, session=session, question='历史', client_request_id=uuid.uuid4(), state='COMPLETE')
        source = {'source_id': f'{document.pk}:1', 'kind': 'CASE', 'locator': 'page:1', 'source_date': None}
        CyberEvent.objects.create(question=origin, seq=1, type='sources', payload={'sources': [source]})
        derived = CyberQuestion.objects.create(user=self.user, session=session, question='改写', client_request_id=uuid.uuid4(), state='COMPLETE', context={'origin_question_ids': [str(origin.pk)]})
        self.assertTrue(valid_turn(self.user, derived))
        self.assertEqual(load_context(self.user, session.pk)['source_refs'], [source])
        document.active = False
        document.save()
        self.assertFalse(valid_turn(self.user, derived))
        self.assertEqual(load_context(self.user, session.pk)['turns'], [])

    def test_cross_expert_synthesis_success_and_failure_fallback(self):
        case = self.seed_case('案件尚未判决')
        law = self.upload_doc('法律适用需要核实', kind='LAW')
        original_chat = providers.chat
        def combined(messages):
            if messages[0]['content'].startswith('你是主协调员'):
                return json.dumps({'facts': [{'text': '案件尚未判决', 'sources': [f'{case.pk}:1']}],
                                   'judgments': [{'text': '法律适用仍须核实', 'sources': [f'{law.pk}:1']}],
                                   'suggestions': [], 'uncertainties': ['来源存在适用条件差异，不应消除差异']})
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=combined):
            question = self.ask('结合案件与法律，下一步怎么办')
            events = self.process_and_stream(question)
        self.assertIn('已确认事实', self.text(events))
        self.assertIn('分析判断', self.text(events))
        self.assertIn('尚需核实', self.text(events))
        self.assertTrue(question.traces.filter(tool='synthesis_complete').exists())
        self.risk(question)
        def broken(messages):
            if messages[0]['content'].startswith('你是主协调员'):
                raise providers.ProviderError('PROVIDER_READ_TIMEOUT')
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=broken):
            question = self.ask('结合案件与法律，下一步怎么办')
            events = self.process_and_stream(question)
        self.assertIn('各专家独立结果', self.text(events))
        question.refresh_from_db()
        self.assertEqual(question.state, 'COMPLETE')
        self.assertTrue(question.traces.filter(tool='synthesis_fallback').exists())
        question.refresh_from_db(); self.assertEqual(question.outcome, 'PARTIAL_FAILURE')

    def test_synthesis_output_phone_is_masked(self):
        case = self.seed_case('案件事实')
        self.upload_doc('法律资料', kind='LAW')
        original_chat = providers.chat
        def combined(messages):
            if messages[0]['content'].startswith('你是主协调员'):
                return json.dumps({'facts': [{'text': '13812345678', 'sources': [f'{case.pk}:1']}], 'judgments': [], 'suggestions': [], 'uncertainties': []})
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=combined):
            events = self.process_and_stream(self.ask('综合案件和法律'))
        text = ''.join(e['data'].get('text', '') for e in events if e['type'] == 'delta')
        self.assertNotIn('13812345678', text)
        self.assertIn('138****5678', text)
        self.assertEqual(events[-1]['type'], 'done')

    def test_partial_expert_failure_is_visible_after_successful_synthesis(self):
        case = self.seed_case('案件事实')
        self.upload_doc('法律资料', kind='LAW')
        original_chat = providers.chat
        def combined(messages):
            system = messages[0]['content']
            if system.startswith('你是legal'):
                raise providers.ProviderError('PROVIDER_READ_TIMEOUT')
            if system.startswith('你是主协调员'):
                return json.dumps({'facts': [{'text': '案件事实', 'sources': [f'{case.pk}:1']}], 'judgments': [], 'suggestions': [], 'uncertainties': []})
            return original_chat(messages)
        with patch.object(providers, 'chat', side_effect=combined):
            question = self.ask('综合案件与法律')
            events = self.process_and_stream(question)
        self.assertIn('法律：查询或生成失败', self.text(events))
        self.assertIn('相关结论尚无法判断', self.text(events))
        question.refresh_from_db()
        self.assertEqual(question.outcome, 'PARTIAL_FAILURE')
