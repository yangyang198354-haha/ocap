import json
from unittest.mock import patch
from django.test import SimpleTestCase
from apps.cyber.react import decide,extend,signature
from apps.cyber.planning import build_plan
from apps.cyber.routing import RouteAction,RoutePlan
from apps.cyber.persona import load_profile


class ReActContractTests(SimpleTestCase):
    def test_planning_retains_late_anchor_without_repeating_body_or_hash(self):
        from apps.cyber.react import planning_observation
        material = dict(text='公告正文。', title='标题', source_id='a',
                        evidence_quotes=[dict(text='公告正文。',hash='ignored'),
                                         dict(text='补充交接情况。',hash='ignored')])
        row = planning_observation(material)
        self.assertEqual(row['text'].count('公告正文。'), 1)
        self.assertIn('补充交接情况。', row['text'])
        self.assertEqual(row['coverage'],'excerpt')
        self.assertNotIn('ignored',str(row))

    def test_append_preserves_executed_tasks_and_adds_pending_dependencies(self):
        plan=build_plan(RoutePlan([RouteAction('search','public_info',query='中房物业',evidence_only=True,task_id='t1'),
            RouteAction('legal','LAW',query='是否合法',task_id='t2',depends_on=['t1'])]),profile=load_profile())
        updated,added=extend(plan,[RouteAction('search','public_info',query='中房物业 后续履行',evidence_only=True)],completed={'t1'})
        self.assertEqual(updated.tasks[0],plan.tasks[0])
        self.assertEqual(len(plan.tasks),2)
        self.assertIn(added[0].id,updated.tasks[1].depends_on)
        self.assertNotEqual(updated.digest,plan.digest)
        from apps.cyber.planning import validate_plan
        validate_plan(updated)

    def test_supplemental_law_is_evidence_for_one_pending_opinion(self):
        from apps.cyber.planning import validate_plan
        plan = build_plan(RoutePlan([
            RouteAction('search','public_info',query='主体',task_id='t1'),
            RouteAction('case','CASE',query='主体',task_id='t2'),
            RouteAction('legal','LAW',query='是否合法',task_id='t3',depends_on=['t1','t2'])
        ]),profile=load_profile())
        extended,added=extend(plan,[RouteAction('legal','LAW',query='交接条款')],completed={'t1','t2'})
        validate_plan(extended)
        self.assertEqual(added[0].completion,'EVIDENCE_ONLY')
        self.assertIn(added[0].id,extended.tasks[2].depends_on)
        self.assertEqual(sum(t.completion!='EVIDENCE_ONLY' for t in extended.tasks),1)

    def test_append_specialist_is_allowed_but_never_risk_or_write(self):
        value={'decision':'query','gaps':['contradiction'],'actions':[{'action':'legal','domain':'LAW','query':'核对条款适用'}]}
        with patch('apps.cyber.providers.chat',return_value=json.dumps(value)):
            decision,gaps,actions=decide('问题',[],round_number=1,seen=set())
        self.assertEqual(decision,'query');self.assertFalse(actions[0].evidence_only)
        for row in [{'action':'search','domain':'my_claims','query':'隐私'}, {'action':'legal','domain':'LAW','query':'x','raw':'secret'}]:
            value['actions']=[row]
            with patch('apps.cyber.providers.chat',return_value=json.dumps(value)):
                self.assertEqual(decide('问题',[],round_number=1,seen=set())[0],'invalid_decision')

    def test_invalid_decisions_and_duplicates_stop(self):
        for raw in ('not-json','[]','{"decision":"finish","gaps":[],"actions":[{}]}'):
            with patch('apps.cyber.providers.chat',return_value=raw):
                self.assertEqual(decide('问题',[],round_number=1,seen=set())[0],'invalid_decision')
        action=RouteAction('search','public_info',query='中房物业')
        raw=json.dumps({'decision':'query','gaps':[],'actions':[{'action':'search','domain':'public_info','query':'中房物业'}]})
        with patch('apps.cyber.providers.chat',return_value=raw):
            self.assertEqual(decide('问题',[],round_number=1,seen={signature(action)})[0],'no_new_query')

    def test_date_range_contract_and_json_fence(self):
        row={'action':'search','domain':'public_info','query':'中房物业 后续履行','time':{'start':'2026-02-02','end':None}}
        value={'decision':'query','gaps':['current_status'],'actions':[row]}
        with patch('apps.cyber.providers.chat',return_value='```json\n'+json.dumps(value)+'\n```') as model:
            self.assertEqual(decide('问题',[],round_number=1,seen=set())[0],'query')
            self.assertIn('禁止把time写成日期字符串',model.call_args[0][0][0]['content'])
        row['time']='2026-02-02'
        with patch('apps.cyber.providers.chat',return_value=json.dumps(value)):
            self.assertEqual(decide('问题',[],round_number=1,seen=set())[0],'invalid_decision')
