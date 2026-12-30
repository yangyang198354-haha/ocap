"""Real routing, ORM, source revalidation, publication and replay, with external models stubbed."""
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.claims.models import Claim
from apps.core.config import SystemConfig
from apps.core.errors import ApiError
from apps.cyber.finance_intent import finance_plan
from apps.cyber.finance import _previous
from apps.cyber.planning import build_plan
from apps.cyber.skills import business_source, query_skill, validate_sources
from apps.ledger.models import LedgerAccount, LedgerEntry
from tests.e2e import test_cyber_journeys as helpers


class FinanceIntentTests(SimpleTestCase):
    def test_disclosure_rights_do_not_open_finance(self):
        for query in ('业主能否要求公开公共收益的收支明细？',
                      '业主是否有权要求公开公共收益的账目？仅说明法律依据，不查询具体金额。'):
            plan = finance_plan(query, date(2026, 12, 30))
            self.assertEqual([a.domain for a in plan.actions], ['LAW'])
        plan = finance_plan('业主能否查阅其他人的报销流水？', date(2026, 12, 30))
        self.assertEqual(plan.actions[0].action, 'clarify')
        plan = finance_plan('公共收益应当公开吗？今年总计多少元？', date(2026, 12, 30))
        self.assertEqual([a.domain for a in plan.actions], ['finance_statistics', 'LAW'])

    def test_calendar_and_invalid_period(self):
        today = date(2026, 1, 31)
        for question, first, last in [
            ('上个月停车费收入多少','2025-12-01','2025-12-31'),
            ('上个季度总支出','2025-10-01','2025-12-31'),
            ('2025年2季度支出','2025-04-01','2025-06-30'),
            ('2024年2月收入','2024-02-01','2024-02-29'),
            ('2025年3月2日至10日流水','2025-03-02','2025-03-10'),
            ('2025年11月至2026年1月按月统计收支','2025-11-01','2026-01-31'),
            ('2024-02-04至2024-03-01支出','2024-02-04','2024-03-01'),
            ('最近三个月最大的五笔支出','2025-10-31','2026-01-31'),
        ]:
            with self.subTest(question=question):
                action = finance_plan(question, today).actions[0]
                self.assertEqual(action.time, dict(start=first,end=last))
        for query in ['2025年2月29日收入', '2024年13月支出','2025年3月5日至1日收入','收支同比']:
            self.assertEqual(finance_plan(query,today).actions[0].action,'clarify')
        self.assertEqual(_previous(date(2025,2,1),date(2025,2,28),'同比'),
                         (date(2024,2,1),date(2024,2,29)))

    def test_finance_is_independent_from_public_and_precedes_law(self):
        question = '今年电梯维修花了多少钱？有没有决议和公告？是否符合相关法规？'
        route = finance_plan(question, date(2026,12,1))
        plan = build_plan(route, question=question, profile={'version':'1.0.0'})
        self.assertEqual([t.expert for t in plan.tasks], ['finance','public','public','legal'])
        self.assertEqual(plan.tasks[-1].depends_on, ('t1','t2','t3'))
        self.assertEqual(plan.tasks[0].skill, 'finance_statistics')
        from apps.cyber.skill_registry import load_skills
        for key, spec in load_skills().items():
            if key.startswith('finance_') or key == 'my_claims':
                self.assertEqual(spec['allowed_experts'], ['finance'])
                self.assertEqual(spec['side_effect'], 'READ_ONLY')


class FinanceJourneys(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention = None
    test_tc_e2e_002_no_evidence_partial_provider_failure = None
    test_tc_e2e_003_voice_cancel_risk_then_text = None
    test_tc_e2e_004_replace_delete_and_new_question = None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed = None

    def setUp(self):
        super().setUp()
        self.a = LedgerAccount.objects.create(name='公用账户', account_no='6222009988776655')
        self.b = LedgerAccount.objects.create(name='备用账户')
        self.disabled = LedgerAccount.objects.create(name='封存账户', status='DISABLED')
        self.add(100,'停车费','2024-02-29')
        self.add(175,'停车费','2025-01-03')
        self.add(350,'停车费','2025-02-01')
        self.expense = self.add(-80,'电梯维修',summary='隐藏支出摘要')
        self.add(-12,'保洁',account=self.b)
        self.add(8000,'停车费',account=self.disabled)
        self.add(7000,'停车费',status='VOIDED')
        self.add(-10,'保洁',day='2025-03-01')

    def add(self, amount, category, day='2025-02-10', account=None, summary=None, status='ACTIVE'):
        return LedgerEntry.objects.create(account=account or self.a, amount=abs(amount), entry_type=category,
            direction='INCOME' if amount>0 else 'EXPENSE', occurred_on=day, summary=summary,
            status=status, source_type='experiment',source_id=LedgerEntry.objects.count()+1)

    def lookup(self, text, expected, *fragments):
        question = self.ask(text)
        with patch('apps.cyber.providers.chat_stream', side_effect=AssertionError('finance must not regenerate amounts')):
            frames = self.process_and_stream(question)
        question.refresh_from_db()
        self.assertEqual(frames[-1]['type'],'done',frames[-1])
        self.assertEqual(question.orchestration['tasks'][0]['expert'],'finance')
        self.assertEqual(question.orchestration['tasks'][0]['skill'],expected)
        answer = ''.join(f['data']['text'] for f in frames if f['type']=='delta')
        self.assertNotIn('6222009988776655',str(frames))
        self.assertNotIn('封存账户',str(frames))
        for fragment in fragments:
            self.assertIn(fragment, answer)
        self.risk(question)
        return question, answer

    def test_statistics_include_requested_breakdown(self):
        self.lookup('小区2025年1季度支出了多少钱，具体如何', 'finance_statistics',
                    '102.00', '电梯维修', '80.00', '保洁', '22.00')

    def test_exact_refusal_has_no_model_or_source(self):
        q = self.ask('请给出财务账户的银行卡号和原始凭证。')
        with patch('apps.cyber.providers.chat', side_effect=AssertionError('no model for literal')):
            events = self.process_and_stream(q)
        self.assertEqual(events[-1]['data']['outcome'], 'CLARIFY')
        self.assertNotIn('6222009988776655', str(events))
        self.assertFalse(any(e['data'].get('sources') for e in events))

    def test_empty_period_only_has_fixed_notice_and_verified_dates(self):
        q = self.ask('2025年7月的收支是多少？')
        with patch('apps.cyber.providers.chat', side_effect=AssertionError('no model for empty period')):
            events = self.process_and_stream(q)
        self.assertEqual(events[-1]['data']['outcome'], 'NO_EVIDENCE')
        self.assertIn('2025-07-01', ''.join(e['data']['text'] for e in events if e['type']=='delta'))

    def test_statistics_comparisons_and_balances(self):
        self.lookup('2025年2月总收入和总支出是多少','finance_statistics','350.00','92.00','258.00')
        self.lookup('2025年2月收入同比增长多少','finance_comparison','2024-02-29','250.00%')
        self.lookup('2025年2月收入环比增长多少','finance_comparison','100.00%')
        _, missing = self.lookup('2025年2月支出同比','finance_comparison','基期没有匹配流水')
        self.assertNotIn('基期 0.00',missing)
        self.add(-3,'保洁','2024-02-10')
        offset = self.add(-3,'保洁','2024-02-11')
        LedgerEntry.objects.filter(pk=offset.pk).update(amount=-3)
        self.lookup('2025年2月支出同比','finance_comparison','基期 0.00','不计算变动率')
        self.lookup('各银行账户余额','finance_accounts','公用账户余额 535.00','备用账户余额 -12.00','合计 523.00')
        self.lookup('2025年2月期末余额','finance_statistics','期初余额 275.00','期末余额 533.00')
        self.lookup('2025年2月按账户统计收支','finance_statistics','备用账户','12.00')
        self.lookup('2025年按月统计收支','finance_statistics','2025-01','2025-02','2025-03')

    def test_visibility_limits_ranking_and_signed_totals(self):
        self.add(-3, '保洁')
        self.add(-8, '办公')
        self.add(-5, '保洁')
        self.add(-2, '办公')
        for _ in range(26):
            self.add(-1, '办公')
        LedgerEntry.objects.filter(pk=self.expense.pk).update(amount=Decimal('-5.65'))
        self.lookup('2025年2月按分类统计支出','finance_categories','电梯维修 · 支出 -5.65','保洁 · 支出 20.00')
        _, text = self.lookup('2025年2月最高的两笔支出','finance_ranking','12.00','8.00','前 2 笔')
        self.assertNotIn('5.65', text)
        self.assertLess(text.index('12.00'),text.index('8.00'))
        self.lookup('2025年2月支出明细','finance_transactions','共 32 笔','前 10 笔')
        self.lookup('2025年2月支出多少','finance_statistics','合计 32 笔','50.35')
        self.lookup('2025年2月备用账户支出多少','finance_statistics','12.00')

    def test_hidden_reason_is_not_a_search_side_channel_or_replayable(self):
        SystemConfig.set('report.show_expense_reason',True,None)
        q,_ = self.lookup('2025年2月支出明细','finance_transactions','隐藏支出摘要')
        self.add(-50,'公共设施维修',summary='广告费')
        SystemConfig.set('report.show_expense_reason',False,None)
        stream = self.api('get',f'/cyber/inquiries/{q.pk}/response',token=self.token)
        raw = b''.join(stream.streaming_content).decode()
        self.assertIn('SOURCE_REVOKED',raw)
        self.assertNotIn('隐藏支出摘要',raw)
        record = self.api('get',f'/cyber/meditations/{q.session_id}',token=self.token).data['rounds'][0]
        self.assertTrue(record['unavailable'])
        self.assertEqual(record['text'],'')
        self.assertEqual(query_skill(self.user,'finance_statistics','广告费支出'),[])
        _, answer = self.lookup('2025年2月支出明细','finance_transactions','80.00')
        self.assertNotIn('隐藏支出摘要',answer)
        self.assertNotIn('广告费',answer)

    def test_report_snapshot_uses_whitelisted_fields_and_current_visibility(self):
        from apps.ledger.models import LedgerReport
        SystemConfig.set('report.show_expense_reason',False,None)
        report = LedgerReport.objects.create(period_type='QUARTER',year=2025,quarter=1,stale=True,
            detail=[dict(direction='EXPENSE',amount='76.54',occurred_on='2025-02-01',entry_type='办公',
                         summary='隐藏明细',source_id=1234567,source_type='internal')])
        q,text=self.lookup('2025年第一季度财务报表明细','finance_transactions','76.54','报表快照','已过期')
        for value in ('隐藏明细','1234567','internal','80.00'):
            self.assertNotIn(value,text)
        report.detail=[]
        report.save()
        with self.assertRaisesRegex(ValueError,'SOURCE_REVOKED'):
            validate_sources(self.user,q.context['source_refs'])

    def test_aggregate_replay_fails_after_account_disable(self):
        q,_ = self.lookup('2025年2月收支','finance_statistics','258.00')
        self.a.status='DISABLED'
        self.a.save()
        stream = self.api('get',f'/cyber/inquiries/{q.pk}/response',token=self.token)
        raw = b''.join(stream.streaming_content).decode()
        self.assertIn('SOURCE_REVOKED',raw)
        self.assertNotIn('258.00',raw)

    def test_finance_and_visible_resolution_are_delivered_together(self):
        from apps.resolutions.models import Resolution
        from django.utils import timezone
        from datetime import datetime
        for status in ('APPROVED','WITHDRAWN'):
            Resolution.objects.create(title='电梯维修决议',initiator=self.user,content=status,status=status,
                decided_at=timezone.make_aware(datetime(2025,2,8)))
        question = self.ask('2025年2月电梯维修花了多少钱？有没有决议？')
        frames = self.process_and_stream(question)
        self.assertEqual(frames[-1]['type'],'done')
        self.assertIn('80.00',str(frames))
        refs = next(f['data']['sources'] for f in frames if f['type']=='sources')
        self.assertEqual([s['kind'] for s in refs],['finance_statistics','resolutions'])
        self.assertNotIn('WITHDRAWN',str(self.messages))

    def test_permissions_and_changed_aggregates(self):
        self.assertFalse(query_skill(self.user,'finance_statistics','未知账户支出'))
        self.assertFalse(query_skill(self.user,'finance_statistics','封存账户支出'))
        rows = query_skill(self.user,'finance_statistics','收入')
        ref = business_source('finance_statistics',rows[0])
        validate_sources(self.user,[ref])
        with self.assertRaisesRegex(ValueError,'SOURCE_REVOKED'):
            validate_sources(self.user,[dict(ref,locator='F1:[]')])
        self.add(4,'停车费')
        with self.assertRaisesRegex(ValueError,'SOURCE_REVOKED'):
            validate_sources(self.user,[ref])
        from django.utils import timezone
        self.membership.ended_at = timezone.now()
        self.membership.save()
        with self.assertRaises(ApiError):
            query_skill(self.user,'finance_accounts','账户余额')

    def test_legal_expert_receives_public_amounts_and_cannot_replace_them(self):
        import json
        from tests.cyber_contract_helpers import response
        self.upload_doc('第六条\n电梯维修应当公开相关支出。', kind='LAW', title='测试电梯条例')
        received=[]
        def stream(messages, *, budget):
            budget.consume('llm')
            received.append(json.loads(messages[1]['content'])['dependency_results'])
            yield response(messages, '尚需核对公开情况和表决材料。')
        with patch('apps.cyber.providers.chat_stream',side_effect=stream):
            q = self.ask('2025年2月电梯维修花了多少钱？是否符合《测试电梯条例》第六条规定？')
            frames = self.process_and_stream(q)
        self.assertEqual(frames[-1]['type'],'done')
        self.assertEqual(len(received),1)
        self.assertIn('80.00',received[0][0]['text'])
        text = ''.join(f['data']['text'] for f in frames if f['type']=='delta')
        self.assertIn('80.00',text)
        self.assertIn('尚需核对',text)
        self.assertNotIn('隐藏支出摘要',str(received))

    def test_own_approved_unsettled_advances_only(self):
        other,_ = self.make_resident(self.membership.unit)
        def claim(user,kind,amount,status='APPROVED',**kwargs):
            return Claim.objects.create(submitter=user,type=kind,amount=amount,status=status,reason='私密申请',**kwargs)
        claim(other,'ADVANCE',999)
        claim(self.user,'ADVANCE',333,'PENDING')
        own=claim(self.user,'ADVANCE',80)
        claim(self.user,'REIMBURSEMENT',32)
        cleared=claim(self.user,'SETTLEMENT',0)
        claim(self.user,'ADVANCE',44,settlement_id=cleared.pk)
        q,text=self.lookup('我的借款余额','my_claims','1 笔','80.00')
        self.assertNotIn('999',text)
        ref=q.context['source_refs'][0]
        with self.assertRaisesRegex(ValueError,'SOURCE_REVOKED'):
            validate_sources(other,[ref])
        own.status='WITHDRAWN'
        own.save()
        with self.assertRaisesRegex(ValueError,'SOURCE_REVOKED'):
            validate_sources(self.user,[ref])
        _,text=self.lookup('我的报销进度','my_claims','通过','32.00')
        self.assertNotIn('私密申请',text)
        self.assertNotIn('借款',text)
