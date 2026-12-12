"""MOD-441: thesaurus seed, artifact merge/fallback, classify_law."""
import json
import os
import tempfile
from unittest.mock import patch

from django.test import SimpleTestCase, tag

from apps.cyber import thesaurus, passages
from apps.cyber.routing import _intent_plan


@tag('unit')
class ThesaurusSeedTests(SimpleTestCase):
    def setUp(self):
        thesaurus.reset()
        self.addCleanup(thesaurus.reset)

    def test_seed_covers_all_domains(self):
        rules = thesaurus.intent_rules()
        domains = {domain for _, _, domain, _ in rules}
        self.assertEqual({'CASE', 'LAW', 'finance_summary', 'GENERAL', 'public_info'}, domains)

    def test_rule_order_preserves_precedence(self):
        rules = thesaurus.intent_rules()
        domains = [domain for _, _, domain, _ in rules]
        self.assertEqual(domains, ['CASE', 'LAW', 'finance_summary', 'GENERAL', 'LAW', 'public_info'])

    def test_law_name_seed_routes_legal_without_classifier(self):
        plan = _intent_plan('民法典第九百四十六条', None)
        self.assertIsNotNone(plan)
        self.assertEqual((plan.actions[0].action, plan.actions[0].domain), ('legal', 'LAW'))

    def test_focus_only_terms_do_not_route(self):
        # “退场”等是检索聚焦词（routable=False），不能把普通问句确定性路由到 legal。
        self.assertIsNone(_intent_plan('中房什么时候退场', None))
        self.assertIsNone(_intent_plan('何时交接', None))
        # 但法规名仍然路由
        plan = _intent_plan('消防法', None)
        self.assertIsNotNone(plan)
        self.assertEqual(plan.actions[0].action, 'legal')

    def test_guidance_rule_name_routes_legal(self):
        plan = _intent_plan('业主大会和业主委员会指导规则', None)
        self.assertIsNotNone(plan)
        self.assertEqual((plan.actions[0].action, plan.actions[0].domain), ('legal', 'LAW'))

    def test_weak_law_plus_public_defers_to_classifier(self):
        # “小区法律”只有弱法律词且命中 public，应让分类器处理（返回 None）。
        self.assertIsNone(_intent_plan('小区法律', None))

    def test_case_plus_law_defers_to_classifier(self):
        self.assertIsNone(_intent_plan('案件法律', None))

    def test_law_focus_includes_seed_focus(self):
        focus = thesaurus.law_focus_terms()
        for term in passages.FOCUS:
            self.assertIn(term, focus)

    def test_classify_law_positive_with_name_and_article(self):
        is_law, laws, articles, focus = thesaurus.classify_law('依据物业管理条例第六十九条退场')
        self.assertTrue(is_law)
        self.assertIn('物业管理条例', laws)
        self.assertIn('第六十九条', articles)
        self.assertIn('退场', focus)

    def test_classify_law_positive_article_only(self):
        is_law, laws, articles, _ = thesaurus.classify_law('按第九百四十六条处理')
        self.assertTrue(is_law)
        self.assertEqual(articles, ['第九百四十六条'])

    def test_classify_law_negative(self):
        is_law, laws, articles, _ = thesaurus.classify_law('今天小区停水了什么时候来水')
        self.assertFalse(is_law)
        self.assertEqual(laws, [])
        self.assertEqual(articles, [])

    def test_classify_law_empty(self):
        self.assertEqual(thesaurus.classify_law(''), (False, [], [], []))
        self.assertEqual(thesaurus.classify_law(None), (False, [], [], []))


@tag('unit')
class ThesaurusArtifactTests(SimpleTestCase):
    def setUp(self):
        thesaurus.reset()
        self.addCleanup(thesaurus.reset)
        self._dir = tempfile.mkdtemp()
        self.path = os.path.join(self._dir, 'thesaurus.json')

    def _patch_env(self):
        return patch.dict(os.environ, {'CYBER_THESAURUS_PATH': self.path})

    def _write(self, data):
        with open(self.path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False)

    def test_missing_artifact_falls_back_to_seed(self):
        with self._patch_env():
            thesaurus.reset()
            entries = thesaurus.load()
        self.assertTrue(entries)
        self.assertTrue(all(e.source == 'seed' for e in entries))

    def test_corrupt_artifact_falls_back_to_seed(self):
        with open(self.path, 'w', encoding='utf-8') as fh:
            fh.write('{this is not json')
        with self._patch_env():
            thesaurus.reset()
            entries = thesaurus.load()
        self.assertTrue(entries)
        self.assertTrue(all(e.source == 'seed' for e in entries))

    def test_wrong_version_ignored(self):
        self._write({'version': 999, 'entries': [{'keyword': 'x', 'expert': 'legal', 'domain': 'LAW',
                                                   'action': 'legal', 'tag': 'law'}]})
        with self._patch_env():
            thesaurus.reset()
            entries = thesaurus.load()
        self.assertNotIn('x', [e.keyword for e in entries])

    def test_generated_entry_merges_and_extends_focus(self):
        self._write({'version': 1, 'entries': [
            {'keyword': '业主大会议事规则', 'expert': 'legal', 'domain': 'LAW', 'action': 'legal',
             'tag': 'law', 'strength': 'strong', 'weight': 0.9, 'source': 'rag_law', 'focus': True},
            {'keyword': '坏条目'},  # 缺字段应被跳过
        ]})
        with self._patch_env():
            thesaurus.reset()
            entries = thesaurus.load()
            focus = thesaurus.law_focus_terms()
        keywords = [e.keyword for e in entries]
        self.assertIn('业主大会议事规则', keywords)
        self.assertNotIn('坏条目', keywords)
        self.assertIn('业主大会议事规则', focus)

    def test_generated_below_focus_weight_excluded_from_focus(self):
        self._write({'version': 1, 'entries': [
            {'keyword': '罕见词', 'expert': 'legal', 'domain': 'LAW', 'action': 'legal',
             'tag': 'law', 'strength': 'strong', 'weight': 0.1, 'source': 'rag_law', 'focus': True},
        ]})
        with self._patch_env():
            thesaurus.reset()
            focus = thesaurus.law_focus_terms()
        self.assertNotIn('罕见词', focus)
