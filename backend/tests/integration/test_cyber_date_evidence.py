from tests.cyber_contract_helpers import response as expert_response
import json
from datetime import datetime,timezone
from unittest.mock import patch
from apps.content.models import ContentPost,ContentPostMedia,MediaItem,MediaText
from apps.cyber import providers
from apps.cyber.evidence_dates import ORDER,sha
from apps.cyber.performance import validate_snapshot
from apps.cyber.skills import business_source,validate_sources
from tests.e2e import test_cyber_journeys as helpers


class DateEvidenceIntegrationTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None

    def fixture(self):
        issuer='成都市成华区住房建设和交通运输局'
        text=f'{issuer}\n{ORDER}\n中房集团成都物业有限公司：\n责令于2026年2月2日00:00前交接退出。\n'
        text+='仅用于OCR上下文容量回归的正文段落。\n'*220
        text+=f'{issuer}\n2026年1月31日'
        image=MediaItem.objects.create(media_type='IMAGE',source='UPLOAD',state='SAVED',sha256='a'*64,
            storage_path='private/test-order.png',created_by_admin_id=self.admin.pk)
        cache=MediaText.objects.create(media=image,sha256=image.sha256,text=text,state='READY')
        post=ContentPost.objects.create(title='关于《'+ORDER+'》的情况更新',status='PUBLISHED',
            published_at=datetime(2026,2,2,13,19,tzinfo=timezone.utc),created_by_admin_id=self.admin.pk,
            doc={'type':'doc','content':[{'type':'image','attrs':{'mediaId':str(image.pk)}}]})
        ContentPostMedia.objects.create(post=post,media=image)
        self.upload_doc('第六十九条\n拒不退出应依法交接，送达及履行仍须核实。',kind='LAW')
        return post,image,cache

    def answer(self,q):
        return ''.join(event.payload.get('text','') for event in q.events.filter(type='delta').order_by('seq'))

    def test_only_separate_date_block_can_survive_a_located_rejection(self):
        self.check_date_recovery('UNSUPPORTED_FACT')

    def test_dated_facts_are_rechecked_after_rejected_legal_certainty(self):
        self.check_date_recovery('LEGAL_CERTAINTY')

    def test_rejected_recovery_clarifies_without_publishing_either_draft(self):
        self.check_date_recovery('LEGAL_CERTAINTY', reject_again=True)

    def check_date_recovery(self, reason, reject_again=False):
        self.fixture()
        seen = []
        def stream(messages, *, budget):
            budget.consume('llm')
            data = json.loads(messages[1]['content'])
            refs = [q['id'] for src in data['evidence_packet']['sources']
                    if src['source_id'].startswith('biz:') for q in src['quotes']]
            yield expert_response(messages,'对方已完成全部交接。',quote_refs=refs)
        def review(messages):
            if '识别全部个人' in messages[0]['content']:
                return '{"complete":true,"entities":[]}'
            paragraphs = json.loads(messages[-1]['content'])
            seen.append(list(paragraphs.values()))
            if len(seen)==1:
                return json.dumps(dict(safe=False,reason=reason,paragraph_id=list(paragraphs)[1]))
            if reject_again:
                return json.dumps(dict(safe=False,reason=reason,paragraph_id=next(iter(paragraphs))))
            return '{"safe":true}'
        with patch.object(providers,'chat_stream',side_effect=stream),patch('apps.cyber.privacy.chat',side_effect=review):
            q=self.ask('中房物业拒不退场是否违法')
            frames=self.process_and_stream(q)
        if reject_again:
            self.assertEqual(len(seen),2)
            self.assertEqual(frames[-1]['data']['outcome'],'CLARIFY')
            self.assertEqual(q.events.get(type='sources').payload['sources'],[])
            self.assertNotIn('已完成全部交接',self.answer(q))
            self.assertNotIn('2026-01-31',self.answer(q))
            return
        self.assertEqual(frames[-1]['data']['outcome'],'PARTIAL_FAILURE')
        self.assertEqual(seen[1],seen[0][:1])
        self.assertNotIn('已完成全部交接',self.answer(q))
        self.assertIn('决定落款日期 2026-01-31',self.answer(q))
        self.assertIn('送达日期 这份材料未见明确日期',self.answer(q))

    def test_graph_keeps_footer_dates_outside_lossy_text_and_audits_expert_input(self):
        post,image,_=self.fixture()
        seen=[]
        def stream(messages,*,budget):
            budget.consume('llm');seen.append(messages[1]['content'])
            data=json.loads(seen[-1])
            self.assertLessEqual(len(json.dumps(messages,ensure_ascii=False)),16000)
            self.assertNotIn('2026年1月31日',data['dependency_results'][0]['text'])
            self.assertEqual(data['evidence_dates'][0]['signature']['date'],'2026-01-31')
            self.assertEqual(data['evidence_dates'][0]['publication']['date'],'2026-02-02')
            self.assertEqual(data['evidence_dates'][0]['delivery']['status'],'not_observed')
            self.assertEqual(data['evidence_dates'][0]['signature']['candidates'][0]['media_id'],str(image.pk))
            yield expert_response(messages,'决定落款日期2026年1月31日，送达日期尚未确认。若依法送达并逾期未履行，需依法判断。')
        with patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'COMPLETE');self.assertEqual(q.outcome,'ANSWERED')
        answer=self.answer(q)
        self.assertIn('公告发布日期 2026-02-02',answer)
        self.assertIn('决定落款日期 2026-01-31',answer)
        self.assertIn('送达日期 这份材料未见明确日期',answer)
        audit=q.traces.get(tool='execution_audit').details
        self.assertTrue(validate_snapshot(audit))
        query=next(o for o in audit['operations'] if o.get('date_facts') and o['kind']=='query')
        expert=next(o for o in audit['operations'] if o.get('evidence_input_hash'))
        self.assertEqual(expert['evidence_input_hash'],sha(seen[0]))
        self.assertEqual(expert['date_facts'],query['date_facts'])
        self.assertFalse(any(d['code']=='date_evidence_retry' for d in audit['decisions']))
        validate_sources(self.user,q.events.get(type='sources').payload['sources'])

    def test_wrong_date_denial_has_one_bounded_correction(self):
        self.fixture();calls=[]
        def stream(messages,*,budget):
            budget.consume('llm');calls.append(messages)
            yield expert_response(messages,'材料未提供决定书落款、送达及履行情况。' if len(calls)==1 else '决定落款日期2026年1月31日，送达日期尚未核实。')
        with patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.outcome,'ANSWERED');self.assertEqual(len(calls),2)
        self.assertNotIn('未提供决定书落款',self.answer(q))
        audit=q.traces.get(tool='execution_audit').details
        self.assertEqual(sum(d['code']=='date_evidence_retry' for d in audit['decisions']),1)

    def test_large_legal_context_shrinks_prose_without_shrinking_date_anchors(self):
        self.fixture()
        law='\n'.join('第'+article+'条\n'+('中房物业拒不退场是否违法，应区分合同解除、交接、退出和送达条件。'*48)
            for article in ('六十八','六十九','七十','七十一','七十二'))
        self.upload_doc(law,kind='LAW',title='长篇条款容量样本')
        case=self.upload_doc('中房物业拒不退场是否违法，尚需核实交接情况。'*220,title='中房物业案件容量样本')
        case.kind='CASE';case.save(update_fields=['kind'])
        seen=[]
        def stream(messages,*,budget):
            budget.consume('llm');data=json.loads(messages[1]['content']);seen.append(data)
            self.assertLessEqual(len(json.dumps(messages,ensure_ascii=False)),16000)
            self.assertEqual(data['evidence_dates'][0]['signature']['date'],'2026-01-31')
            self.assertEqual(data['evidence_dates'][0]['signature']['candidates'][0]['quote'].split('\n')[-1],'2026年1月31日')
            yield expert_response(messages,'决定落款日期2026年1月31日，送达日期尚未确认。')
        with patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.outcome,'ANSWERED');self.assertTrue(seen)
        self.assertTrue(any('节选' in dependency['text'] for dependency in seen[0]['dependency_results']))

    def test_persistent_contradiction_is_not_published_as_a_successful_answer(self):
        self.fixture();calls=[]
        def stream(messages,*,budget):
            budget.consume('llm');calls.append(1);yield expert_response(messages,'决定落款日期为2026年2月2日。')
        with patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertNotEqual(q.outcome,'ANSWERED');self.assertEqual(len(calls),2)
        self.assertNotIn('决定落款日期为2026年2月2日',self.answer(q))

    def test_footer_mutation_still_revokes_the_underlying_source(self):
        _,_,cache=self.fixture()
        def stream(messages,*,budget):
            budget.consume('llm')
            cache.text=cache.text.replace('2026年1月31日','2026年1月30日');cache.save(update_fields=['text'])
            yield expert_response(messages,'决定落款日期2026年1月31日，送达日期尚未确认。')
        with patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.state,'FAILED')
        self.assertEqual(q.events.get(type='error').payload['code'],'SOURCE_REVOKED')
