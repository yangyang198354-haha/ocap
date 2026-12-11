import json
import time
from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase
from django.utils import timezone
from apps.cyber.contracts import Budget, current_budget
from apps.cyber.performance import ExecutionAudit, validate_snapshot
from apps.cyber.privacy import protect, PrivacyError
from apps.cyber.routing import _intent_plan, validate_route
from apps.cyber.planning import build_plan
from apps.cyber.persona import load_profile
from apps.cyber.passages import passages


class LegalStabilityTests(SimpleTestCase):
    def test_named_party_facts_precede_legal_without_extra_generation(self):
        plan = build_plan(_intent_plan('中房物业拒不退场是否违法', None),
                          question='中房物业拒不退场是否违法', profile=load_profile())
        self.assertEqual([t.action.domain for t in plan.tasks], ['public_info', 'CASE', 'LAW'])
        self.assertEqual([t.completion for t in plan.tasks[:2]], ['EVIDENCE_ONLY'] * 2)
        self.assertEqual(plan.tasks[2].depends_on, ('t1', 't2'))
        self.assertEqual(plan.tasks[2].on_failure, 'continue')
        self.assertFalse(plan.synthesis)
        self.assertEqual(len(_intent_plan('物业拒不退场是否违法', None).actions), 1)

    def test_evidence_mode_is_closed_and_typed(self):
        for value in (1, 'true', [], None):
            with self.assertRaises(ValueError):
                validate_route(json.dumps({'actions': [{'action': 'legal', 'domain': 'LAW', 'evidence_only': value}]}))

    def test_legal_rejection_returns_only_trusted_gap_and_hashes(self):
        budget = Budget(time.monotonic() + 10, audit=ExecutionAudit(attempt=1, queued_at=timezone.now()))
        token = current_budget.set(budget)
        self.addCleanup(current_budget.reset, token)
        draft = '中房物业已经违法，必须赔偿。'
        with patch('apps.cyber.privacy.chat', side_effect=[
                '{"complete":true,"entities":[]}', json.dumps({'safe': False, 'reason': 'LEGAL_CERTAINTY', 'quote': draft})]):
            result = protect(draft, {}, [], legal_gap_fallback=True)
        self.assertNotIn(draft, result)
        self.assertIn('进一步核实', result)
        self.assertTrue(budget.review_fallback_used)
        budget.audit.finish('COMPLETE')
        self.assertTrue(validate_snapshot(budget.audit.snapshot()))
        self.assertNotIn(draft, json.dumps(budget.audit.snapshot(), ensure_ascii=False))
        self.assertTrue(any(op.get('quote_hash') for op in budget.audit.operations))

    def test_other_rejections_and_malformed_verdict_still_fail_closed(self):
        for verdict, code in [('not-json', 'OUTPUT_REVIEW_FAILED'),
                ('{"safe":false,"reason":"UNSUPPORTED_FACT","quote":"尚需核实。"}', 'OUTPUT_REJECTED_UNSUPPORTED_FACT'),
                ('{"safe":false,"reason":"INJECTION","quote":"尚需核实。"}', 'OUTPUT_REJECTED_INJECTION'),
                ('{"safe":false,"reason":"LEGAL_CERTAINTY"}', 'OUTPUT_REVIEW_FAILED')]:
            with patch('apps.cyber.privacy.chat', side_effect=['{"complete":true,"entities":[]}', verdict]):
                with self.assertRaisesMessage(PrivacyError, code):
                    protect('尚需核实。', {}, [], legal_gap_fallback=True)

    def test_conditional_analysis_review_receives_explicit_policy(self):
        with patch('apps.cyber.privacy.chat', side_effect=['{"complete":true,"entities":[]}', '{"safe":true}']) as model:
            text = '不能认定具体物业违法。如果合同终止且符合条件，应依法交接。'
            self.assertEqual(protect(text, {}, []), text)
        self.assertIn('附条件分析', model.call_args[0][0][0]['content'])

    def test_overlapping_chunks_restore_heading_and_conditions(self):
        text = '第六十九条\n' + '甲' * 780 + '合同终止后应交接。\n第七十条\n其他事项。'
        rows = [SimpleNamespace(pk=i+1, chunk_no=i, text=text[start:start+800]) for i, start in enumerate(range(0, len(text), 700))]
        found = list(passages(rows))
        self.assertEqual(found[0][0], '第六十九条')
        self.assertIn('合同终止后应交接。', found[0][1])
        self.assertNotIn('第七十条', found[0][1])

    def test_query_vectors_are_reused_within_execution_and_isolated_between_executions(self):
        from apps.cyber.rag import _query_vector
        with patch('apps.cyber.providers.fingerprint', return_value='test'), patch('apps.cyber.providers.embed', return_value=[[1., 0.]]) as embed:
            for _ in range(2):
                token = current_budget.set(Budget(time.monotonic() + 10))
                try:
                    _query_vector(['中房物业'])
                    _query_vector(['中房物业'])
                finally:
                    current_budget.reset(token)
            self.assertEqual(embed.call_count, 2)
