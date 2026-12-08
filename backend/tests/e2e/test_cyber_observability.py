import subprocess,sys
from django.test import SimpleTestCase,tag
@tag('e2e')
class ObservabilityProcessJourneys(SimpleTestCase):
    def test_tc_e2e_480_real_send_task_and_tool_observation(self):
        """US447/448/452 AC473/474/478: real SQLite graph sends, dependencies and persisted observations."""
        r=subprocess.run([sys.executable,'-m','tests.e2e.cyber_observability_runner'],capture_output=True,text=True,timeout=120)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn('"parallel_max": 2',r.stdout)
    def test_tc_e2e_481_trace_migration_roundtrip(self):
        """US454 AC480-01/481-03: actual migration and cascade lifecycle."""
        r=subprocess.run([sys.executable,'-m','tests.e2e.cyber_observability_migration_runner'],capture_output=True,text=True,timeout=120)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn('0005 -> 0006 -> 0005 -> 0006 OK',r.stdout)
