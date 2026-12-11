import json
from datetime import datetime,timezone
from unittest.mock import patch
from apps.content.models import ContentPost,ContentPostMedia,MediaItem,MediaText
from apps.cyber import providers
from apps.cyber.performance import validate_snapshot
from tests.cyber_contract_helpers import response
from tests.e2e import test_cyber_journeys as helpers


class ExpertFeedbackTests(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None

    def fixture(self,*,plain=False):
        text='成都市成华区住房建设和交通运输局\n责令限期退出物业服务区域决定书\n中房物业：\n'
        text+='仅用于长OCR覆盖回归。'*500
        text+='\n责令于2026年2月2日00:00前完成交接并退出。\n成都市成华区住房建设和交通运输局\n2026年1月31日'
        image=MediaItem.objects.create(media_type='IMAGE',source='UPLOAD',state='SAVED',sha256='a'*64,
            storage_path='private/feedback.png',created_by_admin_id=self.admin.pk)
        MediaText.objects.create(media=image,sha256=image.sha256,text=text,state='READY')
        post=ContentPost.objects.create(title='中房物业责令退出情况',status='PUBLISHED',
            published_at=datetime(2026,2,2,13,19,tzinfo=timezone.utc),created_by_admin_id=self.admin.pk,
            doc={'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':'中房物业交接仍需核验。'}]}] if plain else [{'type':'image','attrs':{'mediaId':str(image.pk)}}]})
        ContentPostMedia.objects.create(post=post,media=image)
        self.upload_doc('第六十九条\n中房物业拒不退场是否违法，退出、交接应区分合同和期限条件。',kind='LAW')
        return post

    def run_feedback(self,*,repeat=False,revoke=False,direct=False,plain=False,pre=False):
        post=self.fixture(plain=plain);calls=[];reviews=[]
        def planner(messages):
            if messages[0]['content'].startswith('你是证据协调器'):
                if pre:return '{"decision":"query","gaps":["current_status"],"actions":[{"action":"search","domain":"public_info","query":"中房物业 后续履行"},{"action":"search","domain":"public_info","query":"中房物业 送达结果"}]}'
                return '{"decision":"finish","gaps":[],"actions":[]}'
            if '识别全部个人' in messages[0]['content']:return '{"complete":true,"entities":[]}'
            if '审查不可信候选' in messages[0]['content']:
                reviews.append(messages);return '{"safe":true}'
            return '尚需核实。'
        def stream(messages,*,budget):
            budget.consume('llm');data=json.loads(messages[1]['content']);calls.append(data)
            sid=next((s['source_id'] for s in data['evidence_packet']['sources'] if s['source_id'].startswith('biz:public_info:')),None)
            if len(calls)==1 or repeat:
                gaps=[{'id':'g1','kind':'deadline','state':'not_read' if sid else 'not_found',
                    'needed':'需要核对决定书退出期限。','blocking':True,'source_ids':[sid] if sid else []}]
                requests=[{'gap_id':'g1','action':'fetch_passage' if sid else 'search_public',
                    'query':'中房物业 责令退出期限','source_ids':[sid] if sid else []}]
                if revoke:post.status='DRAFT';post.save(update_fields=['status'])
                yield response(messages,'需要核对决定书退出期限。',gaps=gaps,requests=requests,kind='uncertainty')
            else:
                if direct:
                    gaps=[{'id':'g1','kind':'deadline','state':'not_read','needed':'仍需核对完整退出期限。',
                        'blocking':False,'source_ids':[sid] if sid else []}]
                    yield response(messages,'已取得责令退出公告，具体期限仍需核实。',gaps=gaps)
                    return
                refs=[q['id'] for s in data['evidence_packet']['sources'] for q in s['quotes'] if '00:00前' in q['text']]
                yield response(messages,'现有决定要求于2026年2月2日00:00前交接退出，送达仍须核实。',quote_refs=refs)
        with patch.object(providers,'chat',side_effect=planner),patch('apps.cyber.privacy.chat',side_effect=planner),patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业：拒不退场是否违法' if direct else '中房物业拒不退场是否违法')
            self.process_and_stream(q)
        q.refresh_from_db()
        return q,calls,reviews

    def test_analysis_gap_fetches_full_ocr_and_only_reanalyzes_affected_expert(self):
        q,calls,reviews=self.run_feedback()
        self.assertEqual(q.outcome,'ANSWERED',str(list(q.events.filter(type='error').values('payload')))+str(q.orchestration));self.assertEqual(len(calls),2)
        self.assertNotIn('00:00前',json.dumps(calls[0]['evidence_packet'],ensure_ascii=False))
        self.assertIn('00:00前',json.dumps(calls[1]['evidence_packet'],ensure_ascii=False))
        tasks=q.orchestration['tasks']
        self.assertEqual(len(tasks),5);self.assertEqual(tasks[3]['skill'],'public_passage')
        self.assertEqual(tasks[4]['reanalysis_of'],'t3');self.assertEqual(tasks[2]['superseded_by'],'t5')
        self.assertEqual(q.orchestration['react']['round'],1)
        answer=''.join(e.payload.get('text','') for e in q.events.filter(type='delta'))
        self.assertNotIn('需要核对决定书退出期限。',answer)
        self.assertIn('00:00前',answer)
        review=json.loads(reviews[0][1]['content'].split('\n',1)[1])
        self.assertTrue(any('00:00前' in r['text'] for r in review['quotes']))
        self.assertEqual(len(review['claims']),1)
        audit=q.traces.get(tool='execution_audit').details
        self.assertTrue(validate_snapshot(audit))
        self.assertTrue(any(d['code']=='expert_feedback' for d in audit['decisions']))
        self.assertEqual(sum(o['name']=='fetch_passages' for o in audit['operations']),1)
        self.assertEqual(tasks[4]['result_contract']['claims'][0]['kind'],'conditional_analysis')
        drafts=''.join(e.payload.get('text','') for e in q.events.filter(type='draft'))
        self.assertNotIn('"fact_requests"',drafts);self.assertNotIn('"checks"',drafts)

    def test_single_direct_legal_task_can_request_public_facts_after_analysis(self):
        q,calls,_=self.run_feedback(direct=True)
        self.assertEqual(q.outcome,'ANSWERED',str(list(q.events.filter(type='error').values('payload')))+str(q.orchestration));self.assertEqual(len(calls),2)
        self.assertEqual(len(q.orchestration['tasks']),3)
        self.assertEqual(q.orchestration['tasks'][-1]['reanalysis_of'],'t1')

    def test_repeated_gap_stops_after_one_reanalysis(self):
        q,calls,_=self.run_feedback(repeat=True)
        self.assertEqual(len(calls),2);self.assertEqual(len(q.orchestration['tasks']),5)
        self.assertEqual(q.orchestration['react']['stop_reason'],'reanalysis_limit')

    def test_source_revocation_between_analysis_and_fetch_still_fences_answer(self):
        q,calls,_=self.run_feedback(revoke=True)
        self.assertEqual(q.state,'FAILED');self.assertEqual(len(calls),1)
        self.assertEqual(q.events.get(type='error').payload['code'],'SOURCE_REVOKED')

    def test_same_evidence_reuses_analysis_without_another_model_request(self):
        q,calls,_=self.run_feedback(plain=True)
        self.assertEqual(len(calls),1)
        self.assertEqual(q.outcome,'CLARIFY')
        self.assertNotIn('新增证据',''.join(e.payload.get('text','') for e in q.events.filter(type='delta')))
        audit=q.traces.get(tool='execution_audit').details
        self.assertTrue(any(d['code']=='analysis_cache_hit' for d in audit['decisions']))
        self.assertLessEqual(len(q.orchestration['tasks']),8)

    def test_budget_exhaustion_preserves_gap_instead_of_starting_reanalysis(self):
        from apps.cyber.contracts import Budget
        with patch.object(Budget,'can_start',autospec=True,side_effect=lambda self,**kw:kw.get('seconds')!=25):
            q,calls,_=self.run_feedback()
        self.assertEqual(len(calls),1);self.assertEqual(len(q.orchestration['tasks']),3)
        self.assertEqual(q.outcome,'CLARIFY')
        self.assertEqual(q.orchestration['react']['stop_reason'],'budget_limit')

    def test_preanalysis_and_feedback_share_two_round_budget(self):
        q,calls,_=self.run_feedback(pre=True)
        self.assertEqual(q.outcome,'ANSWERED');self.assertEqual(len(calls),2)
        self.assertEqual(q.orchestration['react']['round'],2)
        self.assertEqual(len(q.orchestration['tasks']),7)
        self.assertEqual(len(q.orchestration['react']['revisions']),2)

    def test_analysis_can_request_law_passages_without_duplicate_expert_generation(self):
        self.fixture()
        new=self.upload_doc('第七十条\nRULE947仅在特定前提下适用。',kind='LAW',title='补充规则')
        calls=[]
        def stream(messages,*,budget):
            budget.consume('llm');data=json.loads(messages[1]['content']);calls.append(data)
            if len(calls)==1:
                gaps=[{'id':'g1','kind':'rule_validity','state':'not_found','needed':'核对RULE947条件',
                    'blocking':True,'source_ids':[]}]
                requests=[{'gap_id':'g1','action':'search_law','query':'RULE947','source_ids':[]}]
                yield response(messages,'需要核对补充规则的适用条件。',gaps=gaps,requests=requests,kind='uncertainty')
            else:
                refs=[q['id'] for s in data['evidence_packet']['sources'] if s['source_id']==f'{new.pk}:1' for q in s['quotes']]
                self.assertTrue(refs)
                yield response(messages,'补充规则仅在特定前提下适用。',quote_refs=refs)
        with patch.object(providers,'chat_stream',side_effect=stream):
            q=self.ask('中房物业：拒不退场是否违法');self.process_and_stream(q)
        q.refresh_from_db();self.assertEqual(q.outcome,'ANSWERED');self.assertEqual(len(calls),2)
        self.assertEqual(len(q.orchestration['tasks']),3)
        self.assertEqual(q.orchestration['tasks'][1]['skill'],'legal_knowledge')
        self.assertEqual(q.orchestration['tasks'][1]['completion'],'EVIDENCE_ONLY')
