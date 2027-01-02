import time
from unittest.mock import MagicMock, patch

import requests
from urllib3.exceptions import ReadTimeoutError
from django.test import SimpleTestCase

from apps.cyber import privacy, providers
from apps.cyber.contracts import Budget, current_budget


class PrivacyDiagnosticTests(SimpleTestCase):
    def test_format_repair_shares_one_budget_and_never_retries_refusal(self):
        budget = Budget(time.monotonic()+60)
        token = current_budget.set(budget)
        self.addCleanup(current_budget.reset, token)
        with patch.object(privacy, 'chat', side_effect=['{}','{"complete":true,"entities":["李小明"]}']) as model:
            self.assertEqual(privacy.protect('李小明',{},[],legal_review=False), '李某明')
            self.assertEqual(model.call_count, 2)
        self.assertEqual(budget.privacy_retries_remaining, 0)
        with patch.object(privacy, 'chat', return_value='{}') as model:
            with self.assertRaisesMessage(privacy.PrivacyError, 'PRIVACY_DISCOVERY_FORMAT'):
                privacy.discover('李小明')
            self.assertEqual(model.call_count, 1)

    def test_review_retries_only_an_empty_protocol_response(self):
        for first in ('{}', '不予展示', '{"safe":false,"quote":"不在正文"}'):
            with self.subTest(first=first):
                token = current_budget.set(Budget(time.monotonic()+60))
                self.addCleanup(current_budget.reset, token)
                replies = ['{"complete":true,"entities":[]}', first, '{"safe":true}']
                with patch.object(privacy, 'chat', side_effect=replies) as model:
                    if first == '{}':
                        self.assertEqual(privacy.protect('正文', {}, [], legal_review=True), '正文')
                        self.assertEqual(model.call_count, 3)
                    else:
                        with self.assertRaisesMessage(privacy.PrivacyError, 'OUTPUT_REVIEW_FAILED'):
                            privacy.protect('正文', {}, [], legal_review=True)
                        self.assertEqual(model.call_count, 2)

    def test_current_candidate_only_and_no_conflicting_approval(self):
        import json
        body = '第一条。\n\n第二条。'
        key = list(privacy.review_paragraphs(body))[1]
        refusal = dict(safe=False, reason='UNSUPPORTED_FACT', paragraph_id=key)
        with self.assertRaisesRegex(privacy.PrivacyError, 'OUTPUT_REJECTED_UNSUPPORTED_FACT') as caught:
            privacy.review_verdict(json.dumps(refusal), candidate=body)
        self.assertEqual(caught.exception.paragraph, 1)
        self.assertEqual(caught.exception.quote, '第二条。')
        for value, text in ((refusal, body+'变更'), (dict(refusal, quote='第二条。'), body),
                            (dict(refusal, safe=True), body), (dict(refusal, paragraph_id=[]), body)):
            with self.assertRaisesRegex(privacy.PrivacyError, 'OUTPUT_REVIEW_FAILED'):
                privacy.review_verdict(json.dumps(value), candidate=text)

    def test_review_masks_before_numbering_and_preserves_complete_paragraph(self):
        import json
        def respond(messages):
            data = json.loads(messages[-1]['content'])
            self.assertEqual(list(data.values()), ['李某明', '如果条件成立，\n则按约处理。'])
            return json.dumps(dict(safe=False, reason='OTHER', paragraph_id=list(data)[1]))
        with patch.object(privacy, 'discover', return_value={'李小明':'李某明'}), \
                patch.object(privacy, 'chat', side_effect=respond) as model:
            with self.assertRaisesRegex(privacy.PrivacyError, 'OUTPUT_REJECTED_OTHER'):
                privacy.protect('李小明\n\n如果条件成立，\n则按约处理。', {}, [])
            self.assertEqual(model.call_count, 1)

    def test_review_reason_is_closed_and_malformed_verdict_fails(self):
        for reason in sorted(privacy.REVIEW_REASONS):
            with self.assertRaisesRegex(privacy.PrivacyError, '^OUTPUT_REJECTED_' + reason + '$'):
                privacy.review_verdict(__import__('json').dumps({'safe':False,'reason':reason}))
        with self.assertRaisesRegex(privacy.PrivacyError, '^OUTPUT_REJECTED_OTHER$'):
            privacy.review_verdict('{"safe":false,"reason":"secret response text"}')
        for raw in ['[]', '{"safe":"true"}', 'bad json']:
            with self.assertRaisesRegex(privacy.PrivacyError, '^OUTPUT_REVIEW_FAILED$'):
                privacy.review_verdict(raw)
        privacy.review_verdict('{"safe":true}')


    def test_output_entity_is_anonymized_then_reviewed(self):
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":["李小明"]}',
            '{"safe":true}',
        ]) as model:
            safe = privacy.protect('相关主体1与李小明尚未判决', {'张某': '相关主体1'}, [], source_text='张某与李小明尚未判决')
        self.assertEqual(safe, '相关主体1与李某明尚未判决')
        self.assertEqual(model.call_count, 2)

    def test_invented_output_entity_is_anonymized_not_rejected(self):
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":["李小明"]}',
            '{"safe":true}',
        ]) as model:
            safe = privacy.protect('李小明尚未判决', {}, [])
        self.assertEqual(safe, '李某明尚未判决')
        self.assertEqual(model.call_count, 2)

    def test_persona_identity_is_never_masked_without_declaration(self):
        """问候/闲聊路径不声明 identity_terms，自介名也不能被当姓名脱敏（回归：赛博→赛某）。"""
        with patch.object(privacy, 'chat', side_effect=['{"complete":true,"entities":["赛博","赛博红枫","李小明"]}']):
            safe = privacy.protect('你好，我是赛博，赛博红枫的智能助理。李小明尚未判决', {}, [],
                                   legal_review=False)
        self.assertEqual(safe, '你好，我是赛博，赛博红枫的智能助理。李某明尚未判决')

    def test_persona_identity_hint_stays_scoped_to_declared_selfintro(self):
        """公开人设名不参与脱敏，但复审提示仍只在调用方声明自介时追加。"""
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":[]}',
            '{"safe":true}',
        ]) as model:
            privacy.protect('我是赛博', {}, [])
        joined = '\n'.join(message['content'] for message in model.call_args_list[-1].args[0])
        self.assertNotIn('本次确定性自介中', joined)

    def test_review_receives_evidence_and_allows_public_contacts(self):
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":[]}',
            '{"safe":true}',
        ]) as model:
            privacy.protect('杨扬的电话是17761280286', {}, [], source_text='通知：杨扬 17761280286',
                            public_names={'杨扬'}, public_phones={'17761280286'})
        verdict_messages = model.call_args_list[-1].args[0]
        joined = '\n'.join(message['content'] for message in verdict_messages)
        self.assertIn('低信任证据包', joined)
        self.assertIn('excerpt', joined)
        self.assertIn('17761280286', joined)
        self.assertIn('公开信息', joined)

    def test_committee_public_names_and_phones_are_kept(self):
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":["杨扬","17761280286","fengheyuan_pub@163.com","17761280286，邮箱"]}',
            '{"safe":true}',
        ]):
            safe = privacy.protect('杨扬的电话是17761280286，邮箱 fengheyuan_pub@163.com', {}, [],
                                   public_names={'杨扬'}, public_phones={'17761280286'})
        self.assertIn('杨扬', safe)
        self.assertIn('17761280286', safe)
        self.assertIn('fengheyuan_pub@163.com', safe)

    def test_other_people_names_and_phones_are_masked(self):
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":["王小明"]}',
            '{"safe":true}',
        ]):
            safe = privacy.protect('王小明 13812345678', {}, [])
        self.assertEqual(safe, '王某明 138****5678')

    def test_direct_phone_and_id_numbers_are_masked(self):
        with patch.object(privacy, 'chat', side_effect=[
            '{"complete":true,"entities":[]}',
            '{"safe":true}',
        ]):
            safe = privacy.protect('联系13812345678或身份证110101199001011234', {}, [])
        self.assertNotIn('13812345678', safe)
        self.assertNotIn('110101199001011234', safe)
        self.assertIn('已隐藏', safe)

    def test_incomplete_rechecks_whole_input_and_aliases_real_entities(self):
        replies = [
            '{"complete":false,"entities":["张三"]}',
            '{"complete":true,"entities":["张三","李四"]}',
        ]
        with patch.object(privacy, 'chat', side_effect=replies) as chat:
            entities = privacy.discover('张三与李四的案件')
        self.assertEqual(entities, {'张三': '张某', '李四': '李某'})
        self.assertEqual(chat.call_count, 2)
        self.assertIn('张三与李四的案件', chat.call_args.args[0][1]['content'])

    def test_incomplete_retry_is_bounded_and_not_marked_safe(self):
        with patch.object(privacy, 'chat', return_value='{"complete":false,"entities":["张某"]}') as chat:
            with self.assertRaisesRegex(privacy.PrivacyError, 'PRIVACY_DISCOVERY_INCOMPLETE'):
                privacy.discover('张某')
        self.assertEqual(chat.call_count, 2)

    def test_protocol_and_entity_errors_stay_distinct_without_retry(self):
        for response, code in [
            ('no JSON', 'PRIVACY_DISCOVERY_FORMAT'),
            ('[]', 'PRIVACY_DISCOVERY_FORMAT'),
            ('{"complete":"true","entities":[]}', 'PRIVACY_DISCOVERY_FORMAT'),
            ('{"complete":true,"entities":["invented"]}', 'PRIVACY_ENTITY_INVALID'),
        ]:
            with self.subTest(code=code), patch.object(privacy, 'chat', return_value=response) as chat:
                with self.assertRaisesRegex(privacy.PrivacyError, code):
                    privacy.discover('张某')
                chat.assert_called_once()

    def test_retry_consumes_actual_model_budget_and_only_one_retry_per_question(self):
        budget = Budget(time.monotonic() + 10, llm_remaining=4)
        token = current_budget.set(budget)
        try:
            with patch.object(providers, 'provider_config', return_value={'model': 'fake', 'base_url': 'https://example.com'}):
                with patch.object(providers, '_request', return_value={
                    'choices': [{'message': {'content': '{"complete":false,"entities":[]}'}}]
                }) as transport, patch.object(privacy, 'chat', providers.chat):
                    for _ in range(2):
                        with self.assertRaisesRegex(privacy.PrivacyError, 'PRIVACY_DISCOVERY_INCOMPLETE'):
                            privacy.discover('案件')
            self.assertEqual(transport.call_count, 3)
            self.assertEqual(budget.llm_remaining, 1)
        finally:
            current_budget.reset(token)

    def test_cancel_before_retry_does_not_issue_another_call(self):
        budget = Budget(time.monotonic() + 10)
        token = current_budget.set(budget)
        def incomplete(messages):
            budget.cancelled = True
            return '{"complete":false,"entities":[]}'
        try:
            with patch.object(privacy, 'chat', side_effect=incomplete) as chat:
                with self.assertRaisesRegex(ValueError, 'CANCELLED'):
                    privacy.discover('案件')
                chat.assert_called_once()
        finally:
            current_budget.reset(token)

    def test_timeout_respects_remaining_deadline_and_allows_model_processing(self):
        with patch.object(providers.time, 'monotonic', return_value=10):
            self.assertEqual(providers.request_timeout(40), (5, 30))
            self.assertEqual(providers.request_timeout(12), (2, 2))
            with self.assertRaisesRegex(ValueError, 'DEADLINE_EXCEEDED'):
                providers.request_timeout(10)

    def test_transport_errors_are_specific_and_credentials_are_not_in_codes(self):
        config = {'base_url': 'https://example.com', 'api_key': 'secret-key', 'model': 'fixture'}
        for streaming in (False, True):
            for failure, code in [
                (requests.ReadTimeout('secret'), 'PROVIDER_READ_TIMEOUT'),
                (requests.ConnectTimeout('secret'), 'PROVIDER_CONNECT_TIMEOUT'),
                (requests.ConnectionError(ReadTimeoutError(None, None, 'secret')), 'PROVIDER_READ_TIMEOUT'),
                (ValueError('bad JSON secret'), 'PROVIDER_BAD_RESPONSE'),
                (ValueError('CANCELLED'), 'CANCELLED'),
            ]:
                with self.subTest(streaming=streaming, code=code):
                    session = MagicMock()
                    response = session.__enter__.return_value.post.return_value.__enter__.return_value
                    response.status_code = 200
                    if streaming:
                        response.iter_lines.side_effect = failure
                    else:
                        response.iter_content.side_effect = failure
                    with patch.object(providers, 'provider_config', return_value=config), patch.object(
                        providers, 'get_provider_config', return_value={'hosts': 'example.com'}
                    ), patch.object(providers.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('8.8.8.8', 443))]), patch.object(
                        providers.requests, 'Session', return_value=session
                    ):
                        with self.assertRaisesRegex((providers.ProviderError, ValueError), '^' + code + '$'):
                            result = providers._request('LLM', '/chat/completions', {}, streaming=streaming)
                            if streaming:
                                list(result)

    def test_http_failures_are_classified_without_exposing_response_body(self):
        config = {'base_url': 'https://example.com', 'api_key': 'secret-key', 'model': 'fixture'}
        for streaming in (False, True):
            for status, code in [(401, 'PROVIDER_AUTH_FAILED'), (403, 'PROVIDER_AUTH_FAILED'),
                                 (429, 'PROVIDER_RATE_LIMITED'), (503, 'PROVIDER_HTTP_ERROR')]:
                with self.subTest(streaming=streaming, status=status):
                    session = MagicMock()
                    response = session.__enter__.return_value.post.return_value.__enter__.return_value
                    response.status_code = status
                    response.text = 'secret-key and private provider response'
                    with patch.object(providers, 'provider_config', return_value=config), patch.object(
                        providers, 'get_provider_config', return_value={'hosts': 'example.com'}
                    ), patch.object(providers.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('8.8.8.8', 443))]), patch.object(
                        providers.requests, 'Session', return_value=session
                    ):
                        with self.assertRaisesRegex(providers.ProviderError, '^' + code + '$'):
                            result = providers._request('LLM', '/chat/completions', {}, streaming=streaming)
                            if streaming:
                                list(result)
