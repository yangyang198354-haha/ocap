"""Application API/worker critical paths, explicitly not browser/device E2E."""
import subprocess,sys
from django.test import SimpleTestCase,tag
from tests.e2e import test_cyber_journeys as helpers

@tag('e2e')
class LangGraphProcessJourneys(SimpleTestCase):
    def test_tc_e2e_470_real_send_parallel_and_dependency(self):
        """US-434/435/436/438/440/442 AC-459/460/461/463/465/467/470."""
        r=subprocess.run([sys.executable,'-m','tests.e2e.cyber_langgraph_runner'],capture_output=True,text=True,timeout=60)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn('"parallel_max": 2',r.stdout);self.assertIn('"dependency_after_predecessor": true',r.stdout)

    def test_tc_e2e_471_real_migration_roundtrip(self):
        """US-439/444 AC-464-01/469-02/470-03."""
        r=subprocess.run([sys.executable,'-m','tests.e2e.cyber_langgraph_migration_runner'],capture_output=True,text=True,timeout=60)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn('0004 -> 0005 -> 0004 -> 0005 OK',r.stdout)

@tag('e2e')
class LangGraphApplicationJourneys(helpers.CyberJourneyTests):
    test_tc_e2e_001_question_experts_sources_audit_review_retention=None
    test_tc_e2e_002_no_evidence_partial_provider_failure=None
    test_tc_e2e_003_voice_cancel_risk_then_text=None
    test_tc_e2e_004_replace_delete_and_new_question=None
    test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed=None

    def test_tc_e2e_472_persona_plan_audit_and_cancel(self):
        """US-432/433/434/435/436/437/439/441/442/443/444 AC-457..470."""
        q=self.ask('你能做什么');events=self.process_and_stream(q);q.refresh_from_db()
        text=''.join(e['data'].get('text','') for e in events)
        self.assertIn('赛博',text);self.assertIn('财务',text);self.assertNotIn('DeepSeek',text)
        task=q.orchestration['tasks'][0]
        self.assertEqual(q.orchestration['engine'],'langgraph');self.assertEqual(task['initiator'],'coordinator')
        self.assertEqual(task['recipient'],'coordinator');self.assertEqual(task['skill'],'selfintro');self.assertEqual(task['status'],'COMPLETE')
        self.assertIn('skill_version',task);self.assertIn('elapsed_ms',task)
        self.assertEqual(self.api('get',f'/cyber/meditations/{q.session_id}',token=self.token).status_code,200)
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{q.pk}',token=self.token).status_code,403)
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{q.pk}',token=self.admin_token).status_code,200)
        self.risk(q)
        cancelled=self.ask('近期查询');self.assertEqual(self.api('post',f'/cyber/inquiries/{cancelled.pk}/disconnect',{},token=self.token).status_code,200)
        cancelled.refresh_from_db();self.assertEqual(cancelled.state,'CANCELLED');self.assertFalse(cancelled.events.filter(type='delta').exists())
