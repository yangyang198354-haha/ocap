import json
import time
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from apps.cyber import evidence, expert_contract, prompts, providers, retrieval_schedule
from apps.cyber.contracts import Budget, current_budget
from apps.cyber.experts import EXPERTS


class PromptTests(SimpleTestCase):
    def test_repair_revalidates_all_sections_without_model_retry(self):
        packet = evidence.packet([dict(source_id='a', locator='1', text='公告。')])
        _, handles = evidence.model_packet(packet)
        raw = dict(public_record=[dict(text='公告。', quote_refs='q1')], rule=None,
                   case_record=None, analysis=None, unverified='尚需核实履行情况。',
                   checks=dict.fromkeys(expert_contract.CHECKS, True))
        audit = Mock()
        budget = Budget(time.monotonic()+60)
        budget.audit = audit
        with patch.object(providers, 'chat_stream', return_value=[json.dumps(raw)]) as stream:
            result = expert_contract.generate([], packet, budget=budget, conditional=True, handles=handles)
        self.assertEqual(result['answer'], '公告。\n\n尚需核实履行情况。')
        self.assertEqual(result['status'], 'partial')
        stream.assert_called_once()
        audit.decision.assert_called_once_with('expert','expert_local_repair', task_id=None,
                                               rule='envelope_fields', mode='first')
        for bad in (dict(raw, checks={}), dict(raw, answer='不一致'), dict(raw, unknown=True),
                    dict(raw, public_record=raw['public_record']*2), dict(raw, unverified='已履行'),
                    dict(raw, rule=dict(text='规则', quote_refs='q404'))):
            with patch.object(providers, 'chat_stream', return_value=[json.dumps(bad)]), \
                    self.assertRaises(providers.ProviderError):
                expert_contract.generate([], packet, budget=budget, conditional=True, handles=handles)
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse('{"answer":false,' + json.dumps(dict(raw,answer='$conditional'))[1:],
                                  packet, conditional=True, handles=handles)

    def test_rights_scope_accepts_limits_and_uncertainty(self):
        for text in ('业主可以要求公开收支。', '业主无权查阅个人信息。', '无法确定业主能否查阅原始凭证。'):
            self.assertTrue(expert_contract.disclosure_answered(text))
        self.assertFalse(expert_contract.disclosure_answered('物业应当向业主公开收支。'))

    def test_version_and_coverage(self):
        self.assertEqual({e.prompt_version for e in EXPERTS.values()}, {prompts.VERSION})
        self.assertEqual(set(prompts.ROLES), set(EXPERTS) - {'risk'})
        for name in prompts.ROLES:
            self.assertTrue(prompts.expert(name).startswith('你是'+name))
        self.assertIn('SUSPECTED', prompts.RISK)
        self.assertIn('paragraph_id', prompts.FACT_REVIEW)

    def test_sections_still_require_evidence_and_checks(self):
        packet = evidence.packet([dict(source_id='a', locator='1', text='公告。')])
        _, handles = evidence.model_packet(packet)
        raw = dict(answer='$conditional', public_record=dict(text='公告。', quote_refs=['q1']),
                   case_record=None, rule=None, analysis=None, unverified='尚需核实履行情况。',
                   checks=dict.fromkeys(expert_contract.CHECKS, True))

        def read(data):
            return expert_contract.parse(json.dumps(data), packet, conditional=True, handles=handles)

        result = read(raw)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['claims'][0]['quote_refs'], [handles['q1']])
        self.assertEqual(result['claims'][0]['kind'], 'document_record')
        for bad in (dict(raw, checks={}), dict(raw, extra='x'), dict(raw, public_record=None),
                    dict(raw, rule={'text':'无依据', 'quote_refs':['q2']}),
                    dict(raw, case_record=[]), dict(raw, unverified='已完成。')):
            with self.assertRaises(providers.ProviderError):
                read(bad)


class ScheduleTests(SimpleTestCase):
    def test_embedding_distinct_keys_overlap_and_identical_share(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextvars import copy_context
        from threading import Barrier
        from apps.cyber.rag import _query_vector
        barrier = Barrier(2)

        def embed(parts):
            barrier.wait(3)
            return [[1., 0.]]

        token = current_budget.set(self.budget)
        try:
            with patch.object(providers, 'fingerprint', return_value='v'), \
                    patch.object(providers, 'embed', side_effect=embed) as calls, \
                    ThreadPoolExecutor(max_workers=3) as pool:
                futures = [pool.submit(copy_context().run, _query_vector, [q]) for q in ('甲','甲','乙')]
                for future in futures:
                    future.result()
                self.assertEqual(calls.call_count, 2)
        finally:
            current_budget.reset(token)

    def setUp(self):
        self.budget = Budget(time.monotonic()+90)
        self.specs = [
            SimpleNamespace(id='a', expert='public', skill='public_info', depends_on=(), completion='EVIDENCE_ONLY'),
            SimpleNamespace(id='b', expert='case', skill='case_knowledge', depends_on=(), completion='EVIDENCE_ONLY'),
            SimpleNamespace(id='c', expert='legal', skill='legal_knowledge', depends_on=('a','b'),
                            on_failure='continue', action=SimpleNamespace(query='移交'))]
        self.tasks = [(s.id, s.expert) for s in self.specs]
        self.cache = {}

    def fetch(self, read):
        token = current_budget.set(self.budget)
        try:
            with patch.object(retrieval_schedule, 'connection', vendor='mysql'), \
                    patch.object(retrieval_schedule, 'current_execution') as runtime:
                runtime.get.return_value.question_limit = 2
                return retrieval_schedule.retrieve_roots(self.tasks, self.specs, read, self.budget,
                                                         '移交？', self.cache, Mock())
        finally:
            current_budget.reset(token)

    def test_cross_reads_overlap_and_keep_dependencies_deferred(self):
        started, release = Event(), Event()

        def read(task):
            self.assertIs(current_budget.get(), self.budget)
            if task[0] == 'b':
                started.set()
                self.assertTrue(release.wait(3))
            if task[0] == 'c':
                self.assertTrue(started.wait(3))
                release.set()
            return task[0]

        rows = self.fetch(read)
        self.assertEqual(rows[:2], ['a','b'])
        self.assertTrue(rows[2]['deferred'])
        self.assertEqual(self.cache, {'c':'c'})

    def test_serial_and_changed_query_do_not_prefetch(self):
        self.budget.max_parallel = 1
        self.fetch(lambda task: task[0])
        self.assertFalse(self.cache)
        self.budget.max_parallel = 2
        self.specs[2].action.query = '需要上游确认'
        self.fetch(lambda task: task[0])
        self.assertFalse(self.cache)

    def test_reader_failure_releases_slot(self):
        def fail(task):
            if task[0] == 'b':
                raise ValueError('CANCELLED')
        with self.assertRaisesRegex(ValueError, 'CANCELLED'):
            self.fetch(fail)
        self.cache.clear()
        self.fetch(lambda task: task[0])
        self.assertEqual(self.cache, {'c':'c'})
