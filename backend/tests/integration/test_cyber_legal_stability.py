from tests.cyber_contract_helpers import response as expert_response
import json
from unittest.mock import patch
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.utils import timezone
from apps.cyber import providers, rag
from apps.cyber.models import CyberChunk
from apps.cyber.skills import validate_sources
from apps.content.models import ContentPost
from tests.e2e import test_cyber_journeys as helpers


class LegalStabilityIntegrationTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention = None
    test_tc_e2e_002_no_evidence_partial_provider_failure = None
    test_tc_e2e_003_voice_cancel_risk_then_text = None
    test_tc_e2e_004_replace_delete_and_new_question = None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed = None

    def law(self):
        return self.upload_doc('第六十九条\n合同终止后物业应退出并移交资料。\n第七十条\n拒绝交接时依法处理。', kind='LAW', title='测试物业条例')

    def test_rejected_fact_is_removed_then_remainder_rechecked_before_delivery(self):
        self.law()
        supported = '合同终止后物业应退出并移交资料。'
        unsupported = '对方已经移交。'
        seen = []
        def stream(messages, *, budget):
            budget.consume('llm')
            result = json.loads(expert_response(messages, supported, kind='document_record'))
            result['answer'] += '\n\n' + unsupported
            result['claims'].append(dict(result['claims'][0], id='c2', text=unsupported))
            yield json.dumps(result)
        def review(messages):
            self.assertFalse(q.events.filter(type__in=['draft', 'sources', 'delta', 'revision']).exists())
            seen.append(messages[0]['content'][:4])
            if len(seen) == 1:
                self.assertIn(unsupported, messages[-1]['content'])
                return json.dumps(dict(safe=False, reason='UNSUPPORTED_FACT', quote=unsupported))
            self.assertNotIn(unsupported, str(messages))
            if '识别全部个人' in messages[0]['content']:
                return '{"complete":true,"entities":[]}'
            return '{"safe":true}'
        q = self.ask('《测试物业条例》第六十九条规定什么？')
        with patch.object(providers, 'chat_stream', side_effect=stream), patch('apps.cyber.privacy.chat', side_effect=review):
            frames = self.process_and_stream(q)
        self.assertEqual(len(seen), 3)
        self.assertEqual(frames[-1]['data']['outcome'], 'PARTIAL_FAILURE')
        self.assertIn(supported, str(frames))
        self.assertNotIn(unsupported, str(frames))
        replay = self.api('get', f'/cyber/inquiries/{q.pk}/response', token=self.token)
        self.assertNotIn(unsupported, b''.join(replay.streaming_content).decode())

    def test_numbered_analysis_refusal_only_keeps_independently_rechecked_record(self):
        self.law()
        fact = '文书记载物业应依法交接。'
        rejected = '该物业已完成全部移交。'
        seen = []
        def stream(messages, *, budget):
            budget.consume('llm')
            raw = json.loads(expert_response(messages, fact, kind='document_record'))
            raw['answer'] = '$claims'
            raw['claims'].append(dict(raw['claims'][0], id='c2', kind='conditional_analysis', text=rejected))
            yield json.dumps(raw)
        def review(messages):
            self.assertFalse(q.events.filter(type__in=['draft','delta','revision','sources']).exists())
            if '识别全部个人' in messages[0]['content']:
                return '{"complete":true,"entities":[]}'
            candidates = json.loads(messages[-1]['content'])
            seen.append(list(candidates.values()))
            if len(seen) == 1:
                return json.dumps(dict(safe=False, reason='UNSUPPORTED_FACT',
                                       paragraph_id=list(candidates)[1]))
            self.assertNotIn(rejected, json.dumps(messages,ensure_ascii=False))
            return '{"safe":true}'
        q = self.ask('《测试物业条例》第六十九条规定什么？')
        with patch.object(providers,'chat_stream',side_effect=stream), patch('apps.cyber.privacy.chat',side_effect=review):
            frames = self.process_and_stream(q)
        self.assertEqual(seen, [[fact,rejected],[fact]])
        self.assertEqual(frames[-1]['data']['outcome'], 'PARTIAL_FAILURE')
        self.assertIn(fact, str(frames))
        self.assertNotIn(rejected, str(frames))
        self.assertNotIn('paragraph_id', str(frames))

    def test_disclosure_question_uses_short_prompt_with_mandatory_review(self):
        self.upload_doc('第五条\n共有部分的经营与收益情况应当公布。',kind='LAW',title='测试条例')
        def stream(messages, *, budget):
            self.assertTrue(providers.fast_response.get())
            self.assertIn('查阅范围', messages[0]['content'])
            data = json.loads(messages[1]['content'])
            self.assertNotIn('materials', data)
            budget.consume('llm')
            yield expert_response(messages, '第五条规定共有部分的经营与收益情况应当公布。仅凭该条无法确定业主可查阅的账目范围。', kind='rule')
        with patch.object(providers,'chat_stream',side_effect=stream) as model:
            q = self.ask('从法律上看业主有权要求公开公共收益的账目吗？')
            frames = self.process_and_stream(q)
        self.assertEqual(model.call_count, 1)
        self.assertEqual(frames[-1]['data']['outcome'], 'ANSWERED')
        audit = q.traces.get(tool='execution_audit').details
        self.assertIn('output_review', [o['name'] for o in audit['operations']])
        self.assertNotIn('output_review_skipped', [d['code'] for d in audit['decisions']])

    def test_duty_only_needs_a_rights_scope_response(self):
        self.upload_doc('第五条\n共有部分的经营与收益情况应当公布。',kind='LAW',title='测试条例')
        def stream(messages, *, budget):
            budget.consume('llm')
            answer = '第五条规定共有部分的经营与收益情况应当公布。'
            if len(messages) > 2:
                self.assertIn('业主能否', messages[-1]['content'])
                answer += '仅凭该条无法确定业主可查阅的账目范围。'
            yield expert_response(messages, answer, kind='rule')
        with patch.object(providers,'chat_stream',side_effect=stream) as model:
            q = self.ask('从法律上看业主有权要求公开公共收益的账目吗？')
            frames = self.process_and_stream(q)
        self.assertEqual(model.call_count, 2)
        self.assertEqual(frames[-1]['data']['outcome'], 'ANSWERED')
        self.assertIn('无法确定', ''.join(e.payload['text'] for e in q.events.filter(type='delta')))

    def test_size_limit_trims_only_whole_records_and_rechecks_retained_evidence(self):
        from apps.cyber.privacy import PrivacyError, protect
        self.law()
        first = '合同终止后物业应退出并移交资料。'
        second = '移交资料的时间尚待确认。'
        checked = []
        def stream(messages, *, budget):
            budget.consume('llm')
            result = json.loads(expert_response(messages, first, kind='document_record'))
            result['answer'] += '\n\n' + second
            result['claims'].append(dict(result['claims'][0], id='c2', text=second))
            yield json.dumps(result)
        def limit(text, *args, **kwargs):
            checked.append(text)
            if len(checked) == 1:
                raise PrivacyError('OUTPUT_REVIEW_SIZE')
            self.assertEqual([c['text'] for c in kwargs['source_text']['claims']], [first])
            return protect(text, *args, **kwargs)
        q = self.ask('《测试物业条例》第六十九条规定什么？')
        with patch.object(providers, 'chat_stream', side_effect=stream), patch('apps.cyber.orchestrator.protect', side_effect=limit):
            frames = self.process_and_stream(q)
        self.assertEqual(checked, [first + '\n\n' + second, first])
        self.assertIn(first, str(frames))
        self.assertNotIn(second, str(frames))
        self.assertEqual(frames[-1]['data']['outcome'], 'PARTIAL_FAILURE')

    def test_invalid_refusal_quote_never_leaks_to_storage_or_replay(self):
        self.law()
        q = self.ask('《测试物业条例》第六十九条规定什么？')
        with patch('apps.cyber.privacy.chat', return_value='{"safe":false,"reason":"UNSUPPORTED_FACT","quote":"假引文"}') as review:
            frames = self.process_and_stream(q)
        self.assertEqual(review.call_count, 1)
        self.assertEqual(frames[-1]['data']['code'], 'OUTPUT_REVIEW_FAILED')
        self.assertFalse(q.events.filter(type__in=['draft','sources','delta','revision']).exists())

    def test_revenue_disclosure_requires_both_concepts_in_one_article(self):
        self.upload_doc('第五条\n共有部分的经营与收益情况应当公布。\n第六条\n不得挪用公共收益。\n第七条\n应当公示收费标准。',
                        kind='LAW', title='测试条例')
        hits = rag.search('从法律上看业主有权要求公开公共收益的账目吗？', kind='LAW')
        self.assertEqual([h.article for h in hits], ['第五条'])
        named = rag.search('《测试条例》第六条公共收益是否要公开？', kind='LAW')
        self.assertEqual([h.article for h in named], ['第六条'])

    def test_single_article_joint_review_preserves_evidence_and_checks(self):
        self.upload_doc('第五条\n电子系统由市住房主管部门维护。', kind='LAW', title='成都市业主电子投票规则')
        seen = []
        def verify(messages):
            seen.append(messages)
            return '{"complete":true,"entities":[],"safe":true,"reason":"","quote":""}'
        def generate(messages, *, budget):
            budget.consume('llm')
            yield expert_response(messages,'由市住房主管部门维护。')
        with patch.object(providers, 'chat_stream', side_effect=generate), \
                patch('apps.cyber.privacy.chat', side_effect=verify):
            q = self.ask('《成都市业主电子投票规则》第五条规定谁维护电子系统？')
            frames = self.process_and_stream(q)
        self.assertEqual(frames[-1]['type'], 'done')
        self.assertEqual(len(seen), 1)
        self.assertEqual(json.loads(seen[0][1]['content'])['quotes'][0]['article'], '第五条')
        decisions = q.traces.get(tool='execution_audit').details['decisions']
        self.assertTrue(any(row['code']=='statute_review_passed' for row in decisions))

    def other_case(self):
        doc = self.upload_doc('其他公司移交案件。', title='其他物业案件')
        # CASE ingestion accepts PDF only; this fixture targets retrieval of an already indexed case.
        doc.kind = 'CASE'
        doc.save(update_fields=['kind'])
        return doc

    def test_named_party_graph_uses_actual_facts_and_complete_articles(self):
        self.law()
        self.other_case()
        ContentPost.objects.create(title='交接通知', status='PUBLISHED', published_at=timezone.now(),
            created_by_admin_id=self.admin.pk, doc={'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':'中房物业：通知只证明已发出交接安排，未证明合同已经解除。'}]}]})
        generated = []
        def stream(messages, *, budget):
            generated.append(messages)
            budget.consume('llm')
            yield expert_response(messages,'现有材料不能认定违法，仍需核实合同解除及交接情况。')
        with patch.object(providers, 'chat_stream', side_effect=stream):
            q = self.ask('中房物业拒不退场是否违法')
            self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual(q.state, 'COMPLETE')
        self.assertEqual(len(generated), 1)
        deps = json.loads(generated[0][1]['content'])['dependency_results']
        self.assertIn('未证明合同已经解除', deps[0]['text'])
        self.assertEqual(deps[1]['status'], 'NO_EVIDENCE')
        self.assertEqual([t['completion'] for t in q.orchestration['tasks']], ['EVIDENCE_ONLY', 'EVIDENCE_ONLY', 'ANSWER_OR_EXPLICIT_GAP'])
        sources = q.events.get(type='sources').payload['sources']
        self.assertEqual({s['article'] for s in sources if s['kind'] == 'LAW'}, {'第六十九条', '第七十条'})
        audit = q.traces.get(tool='execution_audit').details
        self.assertTrue(audit)
        self.assertEqual(audit['sql']['count'], sum(g['count'] for g in audit['sql']['groups']))
        inserts = [g for g in audit['sql']['groups'] if g['command'] == 'INSERT' and 'cyber_cybertrace' in g['tables']]
        self.assertTrue(inserts)
        self.assertLessEqual(sum(g['count'] for g in inserts), 3)

    def test_specific_party_does_not_accept_semantically_similar_other_cases(self):
        self.other_case()
        self.assertEqual(rag.search('中房物业', kind='CASE', exact_subject='中房物业'), [])

    def test_clause_provenance_detects_in_place_changes_and_revocation(self):
        doc = self.law()
        hits = rag.search('物业拒不退场如何交接', kind='LAW')
        self.assertEqual(len(hits), 2)
        sources = [{'source_id':f'{doc.pk}:1', 'kind':'LAW','locator':h.locator,'source_date':None,
                    'article':h.article,'chunk_ids':list(h.chunk_ids),'excerpt_hash':h.excerpt_hash} for h in hits]
        with CaptureQueriesContext(connection) as queries:
            validate_sources(self.user, sources)
        reads = [q for q in queries if 'cyber_cyberdocument' in q['sql'] or 'cyber_cyberchunk' in q['sql']]
        self.assertEqual(len(reads), 2)
        CyberChunk.objects.filter(document=doc).update(text='第六十九条\n已经变化。')
        with self.assertRaisesMessage(ValueError, 'SOURCE_REVOKED'):
            validate_sources(self.user, sources)

    def test_article_number_overrides_generic_withdrawal_and_refusal_terms(self):
        self.law()
        for number in ('第69条', '第六十九条'):
            hits = rag.search('测试物业条例' + number + '如何移交资料', kind='LAW')
            self.assertEqual([h.article for h in hits], ['第六十九条'])
        self.assertEqual(rag.search('测试物业条例第八十条', kind='LAW'), [])
        self.assertEqual(rag.search('民法典第六十九条', kind='LAW'), [])

    def test_exact_article_excludes_documents_that_merely_cite_the_law(self):
        law = self.upload_doc('第九百四十四条\n不得停电催缴。', kind='LAW', title='中华人民共和国民法典')
        self.upload_doc('第九百四十四条\n依据民法典另行制定。', kind='LAW', title='其他条例')
        with patch.object(providers, 'embed', side_effect=AssertionError('unneeded vector')):
            hits = rag.search('民法典第944条规定什么？', kind='LAW')
            self.assertEqual([(h.document_id, h.article) for h in hits], [(law.pk, '第九百四十四条')])
            self.assertEqual(rag.search('《其他规定》第944条', kind='LAW'), [])

    def test_legal_certainty_gate_never_publishes_rejected_model_draft(self):
        self.law()
        def gate(messages):
            if messages[0]['content'].startswith('审查不可信候选'):
                return json.dumps({'safe':False,'reason':'LEGAL_CERTAINTY','paragraph_id':next(iter(json.loads(messages[-1]['content'])))})
            return '{"complete":true,"entities":[]}'
        with patch('apps.cyber.privacy.chat', side_effect=gate):
            q = self.ask('中房物业拒不退场是否违法')
            self.process_and_stream(q)
        q.refresh_from_db()
        self.assertEqual((q.state, q.outcome), ('COMPLETE', 'CLARIFY'))
        final = ''.join(q.events.filter(type='delta').values_list('payload__text', flat=True))
        self.assertFalse(q.events.filter(type__in=['draft','revision']).exists())
        revisions = list(q.events.filter(type='revision').values_list('payload__text', flat=True))
        if revisions:
            final = revisions[-1]
        self.assertIn('进一步核实', final)
        self.assertNotIn('公开事实529', final)
