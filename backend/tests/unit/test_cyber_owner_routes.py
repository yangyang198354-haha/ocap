from datetime import date

from django.test import SimpleTestCase

from apps.cyber import prompts, providers
from apps.cyber.rag import _case_bonus, _case_query
from apps.cyber.public_evidence import _quantity_match
from apps.cyber.routing import _intent_plan
from apps.cyber.temporal import relative_range


class OwnerRouteTests(SimpleTestCase):
    def plan(self, question):
        today = date(2026, 12, 30)
        return _intent_plan(question, relative_range(question, today), today=today)

    def test_recent_and_explicit_quarter(self):
        action = self.plan('最近业委会做了哪些事？').actions[0]
        self.assertEqual(action.domain, 'public_info')
        self.assertEqual(action.time, {'start': '2026-10-02', 'end': '2026-12-30'})
        action = self.plan('2026年第四季度业委会做了哪些事？请只依据该季度的信息公开资料回答。').actions[0]
        self.assertEqual(action.time, {'start': '2026-10-01', 'end': '2026-12-31'})

    def test_named_dispute_combines_public_case_law(self):
        actions = self.plan('中房物业拒不退场是否违法？请结合小区公开资料、案件和法规。').actions
        self.assertEqual([a.domain for a in actions], ['public_info','CASE','LAW'])
        self.assertTrue(all(a.evidence_only for a in actions[:2]))
        self.assertEqual(actions[-1].depends_on, ['t1','t2'])

    def test_case_lookup_and_prompt(self):
        q = '中房相关诉讼的民事判决书里，是否有涉及移交及返还的诉讼请求？'
        self.assertEqual(self.plan(q).actions[0].domain, 'CASE')
        self.assertGreater(_case_bonus(q,'民事判决书','移交及返还'), _case_bonus(q,'民事判决书','开庭'))
        self.assertNotIn('fetch_passage', prompts.expert('case'))
        self.assertIn('fetch_passage', prompts.expert('public'))

    def test_payment_error_no_body(self):
        self.assertEqual(str(providers.http_error(402)), 'PROVIDER_PAYMENT_REQUIRED')
        self.assertEqual(providers.http_error(502).http_status, 502)
        self.assertEqual(str(providers.http_error(502)), 'PROVIDER_HTTP_ERROR')

    def test_search_keeps_case_facts_but_not_response_instructions(self):
        self.assertEqual(_case_query('请检索已上传的民事裁定书，哪份案件材料涉及撤诉，裁定结果是什么？不列当事人信息。'),
                         '民事裁定书 撤诉')
        text = '2025年甲方诉乙方民事裁定书是否记载撤诉'
        self.assertEqual(_case_query(text), text)

    def test_incomplete_ocr_needs_local_quantity_and_correct_unit(self):
        keys = ['小区','业主','委员','每月','补贴','停发','决定','四届','第三','每人']
        context = '小区业主委员每月补贴'
        self.assertTrue(_quantity_match(context+'500元','每月补贴多少钱',keys,True))
        self.assertFalse(_quantity_match(context+'500名','每月补贴多少钱',keys,True))
        self.assertFalse(_quantity_match(context+'。'*120+'500元','每月补贴多少钱',keys,True))
