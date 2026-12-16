import json
from unittest.mock import patch

from django.test import SimpleTestCase
from apps.cyber import evidence, privacy


class StatuteReviewTests(SimpleTestCase):
    def setUp(self):
        material = {'source_id':'1:2', 'locator':'p1', 'article':'第五条', 'text':'由甲机构维护。'}
        quote = evidence.quotes(material)[0]
        self.refs = [dict(material, kind='LAW', chunk_ids=[1], source_date=None,
                          excerpt_hash='a'*64)]
        del self.refs[0]['text']
        self.packet = dict(version=2, evidence_dates=[], quotes=[quote],
            sources=[dict(source_id='1:2', title='测试规则', source_date=None)],
            claims=[dict(id='c1', kind='fact', text=material['text'], expert='legal', quote_refs=[quote['id']])],
            tasks=[dict(expert='legal', status='COMPLETE', gaps=[],
                        coverage=[dict(source_id='1:2', coverage='full_passage')])])
        self.good = dict(safe=True, reason='', quote='', complete=True, entities=[])

    def verify(self, text='由甲机构维护。'):
        return privacy.protect(text, {}, self.refs, source_text=self.packet, statute_lookup=True)

    def test_refusal_cannot_be_retried_to_pass(self):
        refused = dict(self.good, safe=False, reason='UNSUPPORTED_FACT', quote='甲机构')
        with patch.object(privacy, 'chat', return_value=json.dumps(refused)) as chat:
            with self.assertRaisesRegex(privacy.PrivacyError,'OUTPUT_REJECTED_UNSUPPORTED_FACT'):
                self.verify()
            self.assertEqual(chat.call_count, 1)

    def test_entity_preserved_even_if_fallback_does_not_find_it_again(self):
        reply = json.dumps(dict(self.good, entities=['李小明']))
        with patch.object(privacy, 'chat', side_effect=[reply,'{"complete":true,"entities":[]}','{"safe":true}']) as chat:
            self.assertNotIn('李小明', self.verify('由李小明维护。'))
            self.assertNotIn('李小明', chat.call_args.args[0][-1]['content'])

    def test_incomplete_or_malformed_never_skips_independent_checks(self):
        for result in ('{}', 'bad', json.dumps(dict(self.good,complete=False)), '{"safe":true}'):
            with self.subTest(reply=result), patch.object(privacy,'chat',side_effect=[
                    result, '{"complete":true,"entities":[]}', '{"safe":false,"reason":"OTHER","quote":"甲机构"}']):
                with self.assertRaisesRegex(privacy.PrivacyError,'OUTPUT_REJECTED_OTHER'):
                    self.verify()

    def test_excerpt_uses_original_review(self):
        self.packet['tasks'][0]['coverage'][0]['coverage'] = 'excerpt'
        with patch.object(privacy,'chat',side_effect=['{"complete":true,"entities":[]}', '{"safe":true}']) as chat:
            self.assertEqual(self.verify(), '由甲机构维护。')
            self.assertEqual(chat.call_count, 2)
