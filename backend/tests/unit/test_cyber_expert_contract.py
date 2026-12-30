import json
import time
from datetime import date
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase
from apps.cyber import evidence,expert_contract,providers
from apps.cyber.contracts import Budget
from apps.cyber.prompts import expert
from tests.cyber_contract_helpers import response


class ExpertContractTests(SimpleTestCase):
    def test_addressed_group_only_from_one_matching_notice_heading(self):
        question = '定期会议领取通知面向哪类车位业主？'
        def check(body, title='关于定期会议领取通知', q=question):
            packet = evidence.packet([dict(source_id='biz:public_info:1:1', title=title, locator='1', text=body)])
            return expert_contract.audience_lookup(q, packet)
        body = '领取通知\n本小区地下产权车位业主：\n请阅读以下事项。'
        self.assertIn('地下产权车位业主', check(body)['answer'])
        named = body.replace('本小区', '和美苑')
        self.assertIsNone(check(named))
        self.assertIn('地下产权车位业主', check(named, title='和美苑定期会议领取通知')['answer'])
        self.assertIsNone(check(body, title='其他会议通知'))
        self.assertIsNone(check(body, q=question+'有表决权吗？'))
        self.assertIsNone(check(body.replace('地下', '非地下')))
        self.assertIsNone(check(body+'地上租赁车位业主另行安排。'))
        self.assertIsNone(check(body.replace('通知', '更正通知')))

    def test_gap_retry_explains_allowed_states_without_accepting_invalid_enum(self):
        packet = evidence.packet([dict(source_id='a', locator='1', text='公告。')])
        raw = dict(answer='公告。', status='partial', claims=[dict(id='c1',kind='document_record',
                   text='公告。', quote_refs=[packet['sources'][0]['quotes'][0]['id']])],
                   gaps=[dict(id='g1',kind='other',state='unknown',needed='核实',blocking=False,source_ids=[])],
                   fact_requests=[],checks=dict.fromkeys(expert_contract.CHECKS, True))
        with self.assertRaises(providers.ProviderError) as caught:
            expert_contract.parse(json.dumps(raw),packet)
        self.assertIn('not_found', caught.exception.contract_hint)
        self.assertEqual(caught.exception.contract_rule, 'gap_kind_state')

    def test_conditional_requires_explicit_mode_bindings_checks_and_visible_gap(self):
        packet = evidence.packet([dict(source_id='a', locator='1', text='交接公告。')])
        raw = dict(answer='$conditional', claims=[dict(id='c1',kind='document_record',
                   text='交接公告。', quote_refs=[packet['sources'][0]['quotes'][0]['id']])],
                   unverified='目前履行情况尚待核实。',checks=dict.fromkeys(expert_contract.CHECKS, True))
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(raw),packet,assemble=True)
        result = expert_contract.parse(json.dumps(raw),packet,conditional=True)
        self.assertEqual(result['answer'], '交接公告。\n\n目前履行情况尚待核实。')
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['gaps'][0]['source_ids'], [])
        self.assertEqual(result['fact_requests'], [])
        for bad in (dict(raw,unverified='确定违法。'), dict(raw,checks={}),
                    dict(raw,claims=[dict(raw['claims'][0], quote_refs=['qinvalid'])]),
                    dict(raw,claims=[dict(raw['claims'][0],kind='current_fact')])):
            with self.assertRaises(providers.ProviderError):
                expert_contract.parse(json.dumps(bad),packet,conditional=True)

    def test_long_conditional_packet_can_retry_with_exactly_the_same_evidence(self):
        packet,messages,raw=self.fixture()
        size = len(json.dumps(messages, ensure_ascii=False))
        messages[-1]['content'] += '文' * (expert_contract.CONDITIONAL_LIMIT - size)
        with patch.object(providers,'chat_stream',side_effect=[['{}'], [json.dumps(raw)]]) as stream:
            expert_contract.generate(messages,packet,budget=Budget(time.monotonic()+60),conditional=True)
        retry = stream.call_args_list[1].args[0]
        self.assertEqual(retry[:-1], messages)
        self.assertEqual(retry[-1]['content'], expert_contract.CONDITIONAL_RETRY)
        self.assertEqual(len(json.dumps(retry, ensure_ascii=False)),16000)

    def test_bounded_legal_packet_keeps_first_evidence_from_each_domain(self):
        def docs(kind):
            return [dict(source_id=kind+str(i),kind=kind,locator='1',text='公告内容'*75) for i in range(6)]
        ordered = evidence.legal_materials(docs('LAW'),[dict(materials=docs('public_info')),dict(materials=docs('CASE'))])
        packet = evidence.packet(ordered,maximum=3500)
        self.assertTrue(packet['omitted'])
        self.assertEqual([x['source_id'] for x in packet['sources'][:3]], ['LAW0','public_info0','CASE0'])

    def test_short_lookup_requires_one_complete_matching_unqualified_sentence(self):
        def lookup(body):
            packet = evidence.packet([dict(source_id='a', locator='1', text=body)])
            return expert_contract.verbatim_lookup('小区电梯维护是几点？', packet)
        self.assertEqual(lookup('电梯维护从九点开始。')['answer'], '电梯维护从九点开始。')
        packet = evidence.packet([dict(source_id='a', locator='1', text='北区电梯维护从九点开始。')])
        self.assertIsNone(expert_contract.verbatim_lookup('南区电梯维护是几点？', packet))
        for body in ['电梯维护时间另行通知。', '电梯维护九点开始。十点取消。',
                     '电梯维护调整到十一点。', '马路施工九点开始。', '电梯维护请到服务中心。']:
            self.assertIsNone(lookup(body))

    def test_regulation_lookup_must_match_the_activity_and_its_scope(self):
        packet = evidence.packet([dict(source_id='a', locator='1', text='禁止占用消防通道。')])
        def lookup(question):
            return expert_contract.verbatim_lookup(question, packet, regulation=True)
        self.assertEqual(lookup('管理规约可以占用消防通道吗？')['answer'], '禁止占用消防通道。')
        self.assertIsNone(lookup('可以占用消防通道吗？'))
        self.assertIsNone(lookup('管理规约可以临时占用消防通道吗？'))
        self.assertIsNone(lookup('管理规约可以占用消防通道吗？罚款多少？'))
        packet = evidence.packet([dict(source_id='a', locator='1', text='楼道不得堆放杂物。')])
        self.assertIsNone(lookup('管理规约允许堆放杂物吗？'))

    def test_review_reduction_requires_literal_independent_complete_records(self):
        items = []
        for i in range(2):
            material = dict(source_id=str(i), locator='1', text=f'记录{i}。')
            packet = evidence.packet([material])
            ref = packet['sources'][0]['quotes'][0]['id']
            claim = dict(id='c1', kind='document_record', text=material['text'], quote_refs=[ref])
            items.append(dict(expert=SimpleNamespace(id='public'), status='COMPLETE',
                              evidence_packet=packet, contract=dict(claims=[claim], gaps=[])))
        packet = evidence.review_packet(items)
        text = '记录0。\n\n记录1。'
        claims = evidence.independent_records(text, packet)
        self.assertEqual(len(claims), 2)
        reduced = evidence.record_packet(packet, claims[:1])
        self.assertTrue(evidence.valid_review_packet(reduced))
        self.assertEqual([q['text'] for q in reduced['quotes']], ['记录0。'])
        self.assertFalse(evidence.independent_records(text+'额外条件', packet))
        packet['claims'][1]['text'] = '但下雨时除外。'
        self.assertFalse(evidence.independent_records('记录0。但下雨时除外。', packet))
        packet['claims'][1]['text'] = '记录1。'
        packet['claims'][0]['kind'] = 'conditional_analysis'
        self.assertFalse(evidence.independent_records(text, packet))

    def test_audience_location_must_come_from_referenced_quote(self):
        packet = {'sources':[{'quotes':[{'id':'q1','text':'地下产权车位业主'},
                                          {'id':'q2','text':'地上产权车位业主'}]}]}
        result = {'status':'complete','answer':'尚未投票的产权车位业主','claims':[{'quote_refs':['q1']}]}
        check = expert_contract.missing_audience_scope
        self.assertTrue(check('面向哪类业主？', result, packet))
        self.assertFalse(check('何时领取？', result, packet))
        result['answer'] = '尚未投票的地下产权车位业主'
        self.assertFalse(check('面向谁？', result, packet))
        result['claims'][0]['quote_refs'] = ['q2']
        self.assertTrue(check('面向谁？', result, packet))
        result['claims'][0]['quote_refs'].append('q1')
        self.assertFalse(check('面向谁？', result, packet))

    def fixture(self):
        material=evidence.prepare({'source_id':'1:1','locator':'body','text':'依据第六十九条，合同终止后须依法交接。','article':'第六十九条'})
        packet=evidence.packet([material]);messages=[{'role':'system','content':expert('legal')},
            {'role':'user','content':json.dumps({'evidence_packet':packet})}]
        return packet,messages,json.loads(response(messages,'如合同已终止，应依条款核实交接。'))

    def test_concise_assembly_requires_opt_in_and_valid_quotes(self):
        packet, _, raw = self.fixture()
        original = raw['answer']
        raw['answer'] = '$claims'
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(raw), packet)
        self.assertEqual(expert_contract.parse(json.dumps(raw), packet, assemble=True)['answer'], original)
        raw['claims'][0]['quote_refs'] = ['unknown']
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(raw), packet, assemble=True)

    def test_case_cannot_fetch_public_passage_by_document_id(self):
        packet, _, raw = self.fixture()
        raw.update(status='partial', gaps=[dict(id='g1',kind='document_coverage',
            state='not_read',needed='核对原文',blocking=True,source_ids=['1:1'])],
            fact_requests=[dict(gap_id='g1',action='fetch_passage',query='交接',source_ids=['1:1'])])
        with self.assertRaises(providers.ProviderError) as exc:
            expert_contract.parse(json.dumps(raw), packet)
        self.assertEqual(exc.exception.contract_rule, 'fetch_passage_source')
        self.assertIn('search_case', exc.exception.contract_hint)
        raw['fact_requests'][0]['action'] = 'search_case'
        self.assertEqual(expert_contract.parse(json.dumps(raw), packet)['status'], 'partial')

    def test_closed_claim_binding_and_audit_excludes_raw_text(self):
        packet,_,raw=self.fixture()
        result=expert_contract.parse(json.dumps(raw),packet)
        audit=expert_contract.audit_result(result,packet)
        self.assertTrue(expert_contract.valid_audit(audit))
        self.assertNotIn(raw['answer'],json.dumps(audit,ensure_ascii=False))

    def test_single_answer_reference_requires_opt_in_and_verified_quote(self):
        packet, _, raw = self.fixture()
        raw = dict(answer=raw['answer'], status='complete', checks=raw['checks'],
                   quote_refs=raw['claims'][0]['quote_refs'])
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(raw), packet)
        parsed = expert_contract.parse(json.dumps(raw), packet, document_lookup=True)
        self.assertEqual(parsed['claims'][0]['text'], raw['answer'])
        self.assertEqual(parsed['claims'][0]['kind'], 'document_record')
        raw['quote_refs'] = ['q-invalid']
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(raw), packet, document_lookup=True)

    def test_rule_lookup_requires_a_single_verified_article(self):
        packet, _, raw = self.fixture()
        compact = dict(answer=raw['answer'], status='complete', checks=raw['checks'],
                       quote_refs=list(raw['claims'][0]['quote_refs']))
        result = expert_contract.parse(json.dumps(compact), packet, rule_lookup=True)
        self.assertEqual(result['claims'][0]['kind'], 'rule')
        self.assertTrue(expert_contract.valid_audit(expert_contract.audit_result(result, packet)))
        second = evidence.prepare({'source_id':'1:1','locator':'next','text':'另有交接要求。','article':'第七十条'})
        packet['sources'].extend(evidence.packet([second])['sources'])
        compact['quote_refs'].append(packet['sources'][-1]['quotes'][0]['id'])
        with self.assertRaises(providers.ProviderError) as caught:
            expert_contract.parse(json.dumps(compact), packet, rule_lookup=True)
        self.assertEqual(caught.exception.contract_rule, 'rule_requires_one_article')
        compact['quote_refs'].pop()
        packet['omitted'] = [{'source_id': '2:1', 'article': None}]
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(compact), packet, rule_lookup=True)

    def test_exclusive_claim_must_be_grounded_in_its_own_quote(self):
        packet, messages, raw = self.fixture()
        compact = dict(answer='只能通过交接处理。', status='complete', checks=raw['checks'],
                       quote_refs=list(raw['claims'][0]['quote_refs']))
        parsed = expert_contract.parse(json.dumps(compact), packet, rule_lookup=True)
        self.assertTrue(expert_contract.added_restriction(parsed, packet))
        with patch.object(providers, 'chat_stream', side_effect=[
                [json.dumps(compact)], [json.dumps(raw)]]) as stream:
            result = expert_contract.generate(messages, packet, budget=Budget(time.monotonic()+60),
                                              rule_lookup=True)
        self.assertEqual(stream.call_count, 2)
        self.assertEqual(result['answer'], raw['answer'])
        self.assertIn('排他性', stream.call_args.args[0][0]['content'])
        packet['sources'][0]['quotes'][0]['text'] = compact['answer']
        self.assertFalse(expert_contract.added_restriction(parsed, packet))

    def test_rule_lookup_falls_back_to_legal_schema_only(self):
        packet, messages, raw = self.fixture()
        with patch.object(providers, 'chat_stream', side_effect=[['{"status":"partial"}'], [json.dumps(raw)]]) as stream:
            expert_contract.generate(messages, packet, budget=Budget(time.monotonic()+120), rule_lookup=True)
        retry = stream.call_args_list[1].args[0]
        self.assertTrue(retry[0]['content'].startswith(expert('legal')))
        self.assertIn('六个字段', retry[0]['content'])
        self.assertEqual(retry[1], messages[1])

    def test_partial_lookup_retries_with_the_full_contract(self):
        packet, messages, raw = self.fixture()
        calls = []
        def stream(prompt, *, budget):
            calls.append(prompt)
            yield '{"status":"partial"}' if len(calls) == 1 else json.dumps(raw)
        with patch.object(providers, 'chat_stream', stream):
            result = expert_contract.generate(messages, packet, budget=Budget(time.monotonic()+120),
                                              document_lookup=True)
        self.assertEqual(result, raw)
        self.assertTrue(calls[1][0]['content'].startswith(expert('public')))
        self.assertIn('$claims', calls[1][0]['content'])
        self.assertEqual(calls[1][1], messages[1])

    def test_explicit_retry_assembly_checks_quotes_and_rejects_mismatched_answer(self):
        packet, messages, raw = self.fixture()
        retry = dict(raw, answer='$claims')
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(retry), packet)
        bad = dict(raw, answer='无来源的补充结论')
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(bad), packet, retry=True)
        with patch.object(providers, 'chat_stream', side_effect=[[json.dumps(bad)], [json.dumps(retry)]]):
            result = expert_contract.generate(messages, packet, budget=Budget(time.monotonic()+120))
        self.assertEqual(result, raw)
        retry['claims'][0]['quote_refs'] = ['q-invalid']
        with self.assertRaises(providers.ProviderError):
            expert_contract.parse(json.dumps(retry), packet, retry=True)

    def test_fabricated_quote_extra_field_or_unbound_paragraph_is_rejected(self):
        packet,_,raw=self.fixture()
        changes=[lambda r:r['claims'][0].update(quote_refs=['q'+'0'*16]),
            lambda r:r.update(answer=r['answer']+'无来源的确定结论。'),
            lambda r:r.update(arbitrary='执行写操作'),
            lambda r:r['checks'].update(source_bound=False)]
        for change in changes:
            modified=deepcopy(raw);change(modified)
            with self.subTest(modified=modified),self.assertRaisesRegex(providers.ProviderError,'EXPERT_CONTRACT_INVALID'):
                expert_contract.parse(json.dumps(modified),packet)

    def test_gap_cannot_fetch_private_or_unseen_source(self):
        packet,_,raw=self.fixture()
        raw['status']='partial'
        raw['gaps']=[{'id':'g1','kind':'delivery','state':'not_found','needed':'核对送达','blocking':True,'source_ids':['1:1']}]
        raw['fact_requests']=[{'gap_id':'g1','action':'fetch_passage','query':'送达','source_ids':['1:1']}]
        with self.assertRaises(providers.ProviderError):expert_contract.parse(json.dumps(raw),packet)
        raw['fact_requests'][0].update(action='search_public',source_ids=['biz:public_info:9:'+'a'*24])
        with self.assertRaises(providers.ProviderError):expert_contract.parse(json.dumps(raw),packet)

    def test_uncertainty_or_omitted_input_cannot_claim_completion(self):
        packet,_,raw=self.fixture();packet['omitted']=[{'source_id':'2:1','article':None}]
        with self.assertRaises(providers.ProviderError):expert_contract.parse(json.dumps(raw),packet)

    def test_json_draft_decoder_handles_every_fragment_without_leaking_keys(self):
        answer='引用“原文”及换行\n送达待核实，字符😀。'
        wire=json.dumps({'answer':answer,'fact_requests':[{'query':'内部查询'}]},ensure_ascii=True)
        visible=''
        for i in range(len(wire)+1):
            current=expert_contract.answer_prefix(wire[:i])
            self.assertTrue(current.startswith(visible));visible=current
            self.assertNotIn('fact_requests',current)
        self.assertEqual(visible,answer)
        self.assertEqual(expert_contract.answer_prefix('{"claims":[]}'),'')

    def test_invalid_result_retries_only_once(self):
        packet,messages,raw=self.fixture();calls=[]
        def stream(*args,**kwargs):
            calls.append(1);yield '不是JSON'
        with patch.object(providers,'chat_stream',side_effect=stream),self.assertRaises(providers.ProviderError):
            expert_contract.generate(messages,packet,budget=Budget(time.monotonic()+60))
        self.assertEqual(len(calls),2)

    def test_contract_failure_records_rule_and_output_digest(self):
        packet,_,raw=self.fixture()
        raw['answer']=raw['answer']+'额外一句不在主张中的话。'
        with self.assertRaises(providers.ProviderError) as caught:
            expert_contract.parse(json.dumps(raw),packet)
        self.assertEqual(caught.exception.contract_rule,'answer_claims_mismatch')

        packet,_,raw=self.fixture()
        packet['omitted']=[{'source_id':'2:1','article':None}]
        with self.assertRaises(providers.ProviderError) as caught:
            expert_contract.parse(json.dumps(raw),packet)
        self.assertEqual(caught.exception.contract_rule,'complete_with_gap_or_omitted')

    def test_generate_failure_carries_contract_diagnostics(self):
        packet,messages,_=self.fixture()
        def stream(*args,**kwargs):
            yield '{"answer":"x"}'
        with patch.object(providers,'chat_stream',side_effect=stream),self.assertRaises(providers.ProviderError) as caught:
            expert_contract.generate(messages,packet,budget=Budget(time.monotonic()+60))
        details=caught.exception.contract_details
        self.assertEqual(details['rule'],'envelope_fields')
        self.assertEqual(details['output_length'],len('{"answer":"x"}'))
        self.assertEqual(len(details['output_sha256']),16)

    def test_contract_diagnostic_details_pass_observability_whitelist(self):
        from apps.cyber.observability import diagnostic_details
        details={'version':1,'attempt':1,'kind':'task','stage':'expert','status':'FAILED','expert':'public',
                 'task_id':'t1','code':'EXPERT_CONTRACT_INVALID','exception_class':'ProviderError',
                 'contract_rule':'answer_claims_mismatch','output_length':123,'output_sha256':'a'*16}
        self.assertEqual(diagnostic_details(details),details)

    def test_retry_prompt_includes_specific_source_id_hint(self):
        packet,messages,raw=self.fixture()
        bad=deepcopy(raw);bad['status']='partial'
        bad['gaps']=[{'id':'g1','kind':'document_coverage','state':'not_read','needed':'补充材料','blocking':True,
                      'source_ids':['biz:public_info:999:'+'0'*24]}]
        outputs=[json.dumps(bad,ensure_ascii=False),json.dumps(raw,ensure_ascii=False)]
        def stream(*args,**kwargs):
            yield outputs.pop(0)
        with patch.object(providers,'chat_stream',side_effect=stream) as mocked:
            expert_contract.generate(messages,packet,budget=Budget(time.monotonic()+60))
        retry_messages=mocked.call_args_list[1].args[0]
        self.assertIn('gaps.source_ids 必须逐字复制',retry_messages[-1]['content'])
        self.assertIn('1:1',retry_messages[-1]['content'])

    def test_review_packet_carries_source_title_and_beijing_publication_date(self):
        key='biz:public_info:1:'+'a'*24
        material=evidence.prepare({'source_id':key,'locator':'1','title':'关于补贴的声明',
            'source_date':'2026-12-05 16:30:00+00:00','text':'声明正文。'})
        packet=evidence.packet([material])
        data=json.loads(response([{}, {'content':json.dumps({'evidence_packet':packet})}],'最新一条为2026年12月6日发布的《关于补贴的声明》。'))
        reviewed=evidence.review_packet([{'expert':SimpleNamespace(id='public'),'contract':data,'evidence_packet':packet}])
        self.assertTrue(evidence.valid_review_packet(reviewed))
        self.assertEqual(reviewed['sources'],[{'source_id':key,'title':'关于补贴的声明','source_date':'2026-12-06'}])
        reviewed['sources']=[]
        self.assertFalse(evidence.valid_review_packet(reviewed))

    def test_review_packet_keeps_later_expert_anchor_and_rejects_tampering(self):
        packet,messages,raw=self.fixture();items=[]
        for i in range(3):
            material=evidence.prepare({'source_id':f'{i+1}:1','locator':'body','text':f'第{i}份材料的末尾关键事实。'})
            current=evidence.packet([material]);data=json.loads(response([{}, {'content':json.dumps({'evidence_packet':current})}],f'第{i}项条件。'))
            items.append({'expert':SimpleNamespace(id='legal'),'contract':data,'evidence_packet':current})
        reviewed=evidence.review_packet(items)
        self.assertTrue(evidence.valid_review_packet(reviewed))
        self.assertTrue(any('第2份' in q['text'] for q in reviewed['quotes']))
        reviewed['quotes'][-1]['text']='篡改后原文'
        self.assertFalse(evidence.valid_review_packet(reviewed))

    def test_evidence_packet_serializes_date_objects(self):
        material={'source_id':'1:1','locator':'body','text':'公告正文。','source_date':date(2026,2,2)}
        packet=evidence.packet([material])
        self.assertEqual(packet['sources'][0]['source_date'],'2026-02-02')

    def test_law_article_is_complete_or_explicitly_fails_not_prefix_clipped(self):
        material={'source_id':'1:1','locator':'body','article':'第六十九条','text':'条文条件。'*500}
        with self.assertRaisesRegex(providers.ProviderError,'EVIDENCE_MESSAGE_BUDGET'):
            evidence.packet([evidence.prepare(material)])

    def test_role_prompts_have_distinct_responsibilities_and_no_internal_persona(self):
        values=[expert(role) for role in ('community','public','case','legal')]
        self.assertEqual(len(set(values)),4)
        self.assertTrue(all('统一人设' not in text and 'fact_requests' in text for text in values))

    def test_query_alias_and_exit_synonyms_share_fingerprint(self):
        from apps.cyber.react import signature
        from apps.cyber.routing import RouteAction
        self.assertEqual(signature(RouteAction('search','public_info',query='中房物业 后续退场 交接')),
            signature(RouteAction('search','public_info',query='中房集团成都物业有限公司 后续退出 移交')))

    def test_invalid_review_rejection_quote_does_not_trigger_legal_fallback(self):
        from apps.cyber.privacy import protect,PrivacyError
        with patch('apps.cyber.privacy.chat',side_effect=['{"complete":true,"entities":[]}',
                '{"safe":false,"reason":"LEGAL_CERTAINTY","quote":"不在候选中的断言"}']),self.assertRaisesRegex(PrivacyError,'OUTPUT_REVIEW_FAILED'):
            protect('若条件成立则需依条款核实。',{},[],legal_gap_fallback=True)

    def test_invalid_unicode_cannot_enter_draft_or_result(self):
        packet,_,raw=self.fixture();raw['answer']='\ud800';raw['claims'][0]['text']='\ud800'
        with self.assertRaises(providers.ProviderError):expert_contract.parse(json.dumps(raw),packet)
        self.assertEqual(expert_contract.answer_prefix('{"answer":"\\ud800"}'),'')

    def test_passage_cache_revalidates_permissions_before_reuse(self):
        from apps.cyber.public_evidence import version
        row={'id':1,'title':'公告','source_date':'2026-02-02','text':'中房物业交接记录。','images':[]}
        source={'source_id':'biz:public_info:1:'+version(row),'kind':'public_info','locator':'1','source_date':'2026-02-02'}
        budget=Budget(time.monotonic()+60)
        with patch('apps.cyber.skills.validate_sources') as validate,patch('apps.content.models.ContentPost.objects.get',return_value=object()) as get,patch('apps.cyber.public_evidence.media_map',return_value={}),patch('apps.cyber.public_evidence.snapshot',return_value=row):
            evidence.fetch_passages(object(),[source],'交接',budget)
            evidence.fetch_passages(object(),[source],'交接',budget)
            self.assertEqual(get.call_count,1);self.assertEqual(validate.call_count,4)
            validate.side_effect=ValueError('SOURCE_REVOKED')
            with self.assertRaisesRegex(ValueError,'SOURCE_REVOKED'):
                evidence.fetch_passages(object(),[source],'交接',budget)

    def test_fetch_passage_accepts_legacy_public_source_version(self):
        from types import SimpleNamespace as NS
        row={'id':1,'title':'公告','source_date':'2026-02-02','text':'正文','images':[]}
        source={'source_id':'biz:public_info:1:legacy24','kind':'public_info','locator':'1','source_date':'2026-02-02'}
        budget=Budget(time.monotonic()+60)
        post=NS(pk=1,title='公告',published_at='2026-02-02')
        with patch('apps.cyber.skills.validate_sources'), \
             patch('apps.content.models.ContentPost.objects.get',return_value=post), \
             patch('apps.cyber.public_evidence.media_map',return_value={}), \
             patch('apps.cyber.public_evidence.snapshot',return_value=row), \
             patch('apps.cyber.skills.business_version',return_value='legacy24'), \
             patch('apps.content.posts.PostService.summary',return_value='正文'):
            result=evidence.fetch_passages(object(),[source],'正文',budget)
        self.assertEqual(result[0]['text'],'正文')

    def test_full_ocr_read_bound_fails_explicitly_instead_of_truncating(self):
        from apps.cyber.public_evidence import version
        row={'id':1,'title':'公告','source_date':'2026-02-02','text':'正文','images':[{'media_id':'image1'}]}
        source={'source_id':'biz:public_info:1:'+version(row),'kind':'public_info','locator':'1','source_date':'2026-02-02'}
        media={'image1':SimpleNamespace(text=SimpleNamespace(text='字'*100001))}
        with patch('apps.cyber.skills.validate_sources'),patch('apps.content.models.ContentPost.objects.get',return_value=object()),patch('apps.cyber.public_evidence.media_map',return_value=media),patch('apps.cyber.public_evidence.snapshot',return_value=row),self.assertRaisesRegex(providers.ProviderError,'EVIDENCE_MESSAGE_BUDGET'):
            evidence.fetch_passages(object(),[source],'期限',Budget(time.monotonic()+60))

    def test_request_audit_field_cannot_carry_raw_model_text(self):
        from apps.cyber.performance import ExecutionAudit,validate_snapshot
        from django.utils import timezone
        audit=ExecutionAudit(attempt=1,queued_at=timezone.now())
        audit.decision('expert','expert_feedback',request_hash='原文身份不应写入摘要字段')
        audit.finish('COMPLETE')
        self.assertFalse(validate_snapshot(audit.snapshot()))

    def test_targeted_service_quote_is_not_evicted_by_early_deadline_mentions(self):
        text='此前整改期限待核实。另一份通知的履行期限尚有争议。'+'资料背景。'*900+'\n送达回证：2026年3月9日已签收。'
        material={'source_id':'1:1','locator':'body','text':text}
        generic=evidence.quotes(material)
        targeted=evidence.quotes(material,query='中房物业 送达回证')
        self.assertFalse(any('2026年3月9日' in q['text'] for q in generic))
        self.assertTrue(any('2026年3月9日' in q['text'] for q in targeted))
        self.assertLessEqual(len(targeted),3)
