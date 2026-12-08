"""US-428/426 real worker processes; controlled offline external providers."""
import subprocess,sys
from django.test import SimpleTestCase,tag
@tag('e2e')
class CyberV2TimelineTests(SimpleTestCase):
    def test_tc_e2e_440_risk_slot_independent(self):
        """US-426/428 AC-452-01 AC-456-04."""
        result=subprocess.run([sys.executable,'-m','tests.e2e.cyber_timeline_runner'],capture_output=True,text=True,timeout=65)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('"second_complete_before_risk_finished": true',result.stdout)
        for key in ('questions_share_worker','graph_reused','cancelled_question_cannot_publish','next_question_after_cancel'):
            self.assertIn('"' + key + '": true', result.stdout)
        print(result.stdout)
    def test_tc_e2e_441_real_migration_roundtrip(self):
        """US-424/430 AC-448-02 AC-454-01 AC-456-02."""
        result=subprocess.run([sys.executable,'-m','tests.e2e.cyber_migration_runner'],capture_output=True,text=True,timeout=65)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('independent legacy session backfill OK',result.stdout)
        print(result.stdout)
