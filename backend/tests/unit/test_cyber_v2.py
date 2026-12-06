"""US-419/427/429: deterministic unit coverage for AC-443,451,453."""
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from django.test import SimpleTestCase, tag
from django.core.exceptions import ValidationError
from apps.cyber.contracts import Budget
from apps.cyber.routing import route
from apps.cyber.models import CyberTrace
@tag('unit')
class CyberV2UnitTests(SimpleTestCase):
    def test_tc_unit_440_recent_synonyms(self):
        """US-419 AC-443-01."""
        for q in ['最近公开通知','近期公开通知','最近的公开通知']:
            with patch('apps.cyber.providers.chat',side_effect=AssertionError('unnecessary classifier')):
                a=route(q,{},Budget(time.monotonic()+10)).actions[0]
            self.assertEqual((a.action,a.domain),('recent','public_info'))
    def test_tc_unit_441_unbound_followup(self):
        """US-419 AC-443-02."""
        a=route('那后来呢',{},Budget(time.monotonic()+10)).actions[0]
        self.assertEqual(a.action,'clarify'); self.assertIn('哪个案件',a.clarify)
    def test_tc_unit_442_concurrent_budget(self):
        """US-427 AC-451-01: parallel charging cannot overspend."""
        b=Budget(time.monotonic()+10,llm_remaining=3)
        def consume(_):
            try: b.consume('llm'); return 1
            except ValueError as e: self.assertEqual(str(e),'BUDGET_EXHAUSTED'); return 0
        with ThreadPoolExecutor(max_workers=8) as pool: self.assertEqual(sum(pool.map(consume,range(30))),3)
        self.assertEqual(b.llm_remaining,0)
    def test_tc_unit_443_cancel_stops_new_charges(self):
        """US-427 AC-451-02."""
        for b,code in [(Budget(time.monotonic()+10,cancelled=True),'CANCELLED'),(Budget(0),'DEADLINE_EXCEEDED')]:
            with self.assertRaisesRegex(ValueError,code): b.consume('llm')
            self.assertEqual(b.llm_remaining,12)
    def test_tc_unit_444_trace_numeric_whitelist(self):
        """US-429 AC-453-02: reject raw text, bool and nonfinite metrics before DB."""
        for metrics in [[{'cosine':float('nan'),'coverage':0}], [{'cosine':True,'coverage':0}], [{'cosine':0,'coverage':float('inf')}], [{'raw':'secret'}], [{'cosine':0,'coverage':0}]*6]:
            with self.assertRaisesRegex(ValidationError,'INVALID_TRACE_METRICS'): CyberTrace(metrics=metrics).save()
    def test_tc_unit_445_real_provider_stream_ignores_reasoning(self):
        """US-426 AC-450-02: exercise real SSE parser, only network Session/DNS substituted."""
        import json
        from unittest.mock import MagicMock
        from apps.cyber import providers
        session=MagicMock(); response=session.__enter__.return_value.post.return_value.__enter__.return_value
        response.status_code=200
        response.iter_lines.return_value=iter([b'data: '+json.dumps({'choices':[{'delta':{'reasoning_content':'PRIVATE COT','content':'safe'}}]}).encode(),b'data: [DONE]'])
        cfg={'base_url':'https://example.com','api_key':'fixture-only','model':'test'}
        with patch.object(providers,'provider_config',return_value=cfg), patch.object(providers,'get_provider_config',return_value={'hosts':'example.com'}), patch.object(providers.socket,'getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]), patch.object(providers.requests,'Session',return_value=session):
            b=Budget(time.monotonic()+10)
            text=''.join(providers.chat_stream([{'role':'user','content':'test'}],budget=b))
        self.assertEqual(text,'safe'); self.assertNotIn('PRIVATE',text); self.assertEqual(b.llm_remaining,11)
        self.assertIs(session.__enter__.return_value.post.call_args.kwargs['json']['stream'],True)
        self.assertIs(session.__enter__.return_value.post.call_args.kwargs['allow_redirects'],False)
