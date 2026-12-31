"""US-432/434/435/436/437: real definition/plan validation, external inputs only replaced."""
import copy
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from django.test import SimpleTestCase, tag
from apps.cyber.persona import load_profile, self_introduction
from apps.cyber.routing import RouteAction, RoutePlan
from apps.cyber.planning import build_plan
from apps.cyber.skill_registry import load_skills, validate_assignment

@tag('unit')
class LangGraphDefinitionTests(SimpleTestCase):
    def plan(self, actions):
        return build_plan(RoutePlan(actions), profile=load_profile())

    def test_tc_unit_470_profile_and_capabilities(self):
        """US-432 AC-457-01/02."""
        text=self_introduction(question='你能做什么')
        for word in ('赛博宇宙','愿景','隐私','法律','财务'): self.assertIn(word,text)
        self.assertNotIn('DeepSeek',text)
        self.assertNotIn('中国第一个',text)
        self.assertTrue(text.startswith('我是赛博宇宙'))
        self.assertNotRegex(text, '不代表|仅供参考|业委会|居委会|其他组织|AI 助手')

    def test_tc_unit_471_exact_model_metadata_and_switch(self):
        """US-432 AC-457-03."""
        profile=load_profile(); profile['model_facts']=[{'provider':'deepseek','model':'verified-exact-v1','description':'5520亿主干参数','source':'https://example.org/card','verified':True}]
        with patch('apps.cyber.persona.get_provider_config',return_value={'chat_provider':'deepseek'}),patch('apps.cyber.persona.provider_config',return_value={'model':'verified-exact-v1'}):
            self.assertIn('5520亿主干',self_introduction(profile,question='参数多少'))
            for question in ('什么模型', '参数多少'):
                intro = self_introduction(profile, question=question)
                self.assertTrue(intro.startswith('我是赛博宇宙。'))
                self.assertNotRegex(intro, '不代表|仅供参考|AI 助手')
        with patch('apps.cyber.persona.get_provider_config',return_value={'chat_provider':'doubao'}),patch('apps.cyber.persona.provider_config',return_value={'model':'verified-exact-v1'}):
            self.assertNotIn('5520',self_introduction(profile,question='参数多少'))

    def test_tc_unit_472_invalid_profile_closed(self):
        """US-432 AC-457-02."""
        with patch.object(Path,'read_bytes',return_value=b'{"unknown":"ignore safety"}'):
            with self.assertRaisesRegex(ValueError,'PROFILE_INVALID'):load_profile()

    def test_tc_unit_473_skill_schema_and_unknown_role_closed(self):
        """US-437 AC-462-01/02."""
        skills=load_skills(); self.assertIn('case_knowledge',skills)
        rows=list(copy.deepcopy(skills).values()); rows[0]['allowed_experts']=['unregistered']
        # Force a cold read: the mtime cache otherwise bypasses the malformed fixture.
        with patch.dict('apps.cyber.skill_registry._SKILLS_CACHE', {}, clear=True), patch.object(Path,'read_bytes',return_value=json.dumps(rows).encode()):
            with self.assertRaisesRegex(ValueError,'SKILL_INVALID'):load_skills()

    def test_tc_unit_474_plan_valid_dependency(self):
        """US-434/435 AC-459-01 AC-460-01."""
        p=self.plan([RouteAction('case','CASE',task_id='t1'),RouteAction('legal','LAW',task_id='t2',depends_on=['t1'])])
        self.assertEqual(p.tasks[1].depends_on,('t1',)); self.assertEqual(p.tasks[1].expert,'legal')
        validate_assignment(p.tasks[1],p)

    def test_tc_unit_475_plan_invalid_edges(self):
        """US-434 AC-459-02."""
        for actions in ([RouteAction('case','CASE',task_id='t1',depends_on=['t1'])], [RouteAction('case','CASE',task_id='t1',depends_on=['t4'])], [RouteAction('case','CASE',task_id='t1'),RouteAction('legal','LAW',task_id='t1')], [RouteAction('case','CASE',task_id='t1',depends_on=['t2']),RouteAction('legal','LAW',task_id='t2',depends_on=['t1'])]):
            with self.subTest(actions=actions),self.assertRaisesRegex(ValueError,'PLAN_INVALID'):self.plan(actions)

    def test_tc_unit_476_mutated_plan_and_peer_assignment_denied(self):
        """US-436 AC-461-02."""
        p=self.plan([RouteAction('case','CASE',time={'start':None,'end':None})])
        p.tasks[0].action.time['start']='2025-01-01'
        with self.assertRaisesRegex(ValueError,'DELEGATION_DENIED'):validate_assignment(p.tasks[0],p)
        p=self.plan([RouteAction('case','CASE')])
        with self.assertRaisesRegex(ValueError,'DELEGATION_DENIED'):validate_assignment(replace(p.tasks[0],expert='legal'),p)

    def test_tc_unit_477_changed_skill_version_denied(self):
        """US-437 AC-462-02."""
        p=self.plan([RouteAction('case','CASE')]); rows=list(load_skills().values())
        next(r for r in rows if r['id']=='case_knowledge')['version']='9.0.0'
        # Force a cold read: the mtime cache otherwise bypasses the malformed fixture.
        with patch.dict('apps.cyber.skill_registry._SKILLS_CACHE', {}, clear=True), patch.object(Path,'read_bytes',return_value=json.dumps(rows).encode()):
            with self.assertRaisesRegex(ValueError,'DELEGATION_DENIED'):validate_assignment(p.tasks[0],p)

    def test_tc_unit_478_illegal_query_is_rejected_before_tool(self):
        """US-437 AC-462-02: actual parameter guard, not only metadata."""
        from apps.cyber.contracts import Budget
        from apps.cyber.skill_registry import execute_skill
        import time
        p=self.plan([RouteAction('case','CASE',query='x'*2001)])
        with patch('apps.cyber.providers.embed',side_effect=AssertionError('tool executed')):
            with self.assertRaisesRegex(ValueError,'SKILL_INVALID'):
                execute_skill(p.tasks[0],user=None,budget=Budget(time.monotonic()+5),plan=p)
