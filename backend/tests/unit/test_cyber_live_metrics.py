import json
from unittest import TestCase
from unittest.mock import MagicMock, patch

from tests.remote.cyber_live import CASES, measure, paired_cases, summary


class LiveMetricsTests(TestCase):
    def test_paired_cases_and_missing_wake_metrics(self):
        order = [case[0] for pair in paired_cases() for case in pair]
        self.assertEqual(order, ['P1','L1','H1','H2','L3','P2'])
        self.assertEqual([case[0] for pair in paired_cases(True) for case in pair], order[::-1])
        row = dict(hit1=True, hit3=True, outcome='ANSWERED', fact=True, done=1000)
        result = summary([row, dict(row, wake_delay=0)])
        self.assertEqual(result['wake_delay']['n'], 1)
        self.assertEqual(result['wake_delay']['median_ms'], 0)

    def test_live_comment_only_marks_the_following_event(self):
        client = MagicMock()
        client.post.return_value.json.return_value = {'id': 'test'}
        stream = client.get.return_value.__enter__.return_value
        stream.iter_lines.return_value = [
            b': live', b'', b'data: {"type":"draft","data":{"text":"text"}}',
            b'data: {"type":"delta","data":{"text":"answer"}}',
            b'data: {"type":"done","data":{"outcome":"ANSWERED"}}',
        ]
        _, row, _ = measure(client, 'http://localhost/test', CASES[0], 'test')
        self.assertTrue(row['first_live'])
        self.assertEqual(row['live_frames'], 1)

    def test_mobile_and_web_would_skip_mixed_frames_or_reject_gaps(self):
        client = MagicMock()
        client.post.return_value.json.return_value = {'id': 'test'}
        stream = client.get.return_value.__enter__.return_value
        for lines in ([b': live', b'data: {}'],
                      [b'data: {"seq":2,"type":"done","data":{"outcome":"ANSWERED"}}']):
            stream.iter_lines.return_value = lines
            with self.assertRaisesRegex(ValueError, 'SSE_'):
                measure(client, 'http://localhost/test', CASES[0], 'test')

    def test_withheld_content_does_not_hide_terminal_review_error(self):
        client = MagicMock()
        client.post.return_value.json.return_value = {'id': 'test'}
        stream = client.get.return_value.__enter__.return_value
        stream.iter_lines.return_value = [
            b'data: {"seq":1,"type":"thinking","data":{}}',
            b'data: {"seq":3,"type":"process","data":{}}',
            b'data: {"seq":4,"type":"error","data":{"code":"OUTPUT_REJECTED_UNSUPPORTED_FACT"}}',
        ]
        _, row, _ = measure(client, 'http://localhost/test', CASES[0], 'test')
        self.assertEqual(row['sequence_gap_count'], 1)
        self.assertEqual(row['outcome'], 'OUTPUT_REJECTED_UNSUPPORTED_FACT')
        self.assertEqual(summary([row])['failed'], 1)

    def test_receipt_is_not_text_and_revision_replaces_preview(self):
        events = [
            ('process', {}),
            ('draft', {'text': '  '}),
            ('draft', {'text': '初稿'}),
            ('sources', {'sources': [{'source_id': 'biz:public_info:28'}]}),
            ('delta', {'text': '10月11日'}),
            ('revision', {'text': '需核实'}),
            ('done', {'outcome': 'ANSWERED'}),
        ]
        client = MagicMock()
        client.post.return_value.json.return_value = {'id': 'test'}
        stream = client.get.return_value.__enter__.return_value
        stream.iter_lines.return_value = [
            b'data: ' + json.dumps(dict(type=kind, data=data)).encode() for kind, data in events
        ]
        with patch('tests.remote.cyber_live.time.perf_counter', side_effect=range(30)):
            _, row, text = measure(client, 'http://localhost/test', CASES[0], 'test')
        self.assertLess(row['receipt'], row['first'])
        self.assertLess(row['first'], row['delta'])
        self.assertLess(row['delta'], row['done'])
        self.assertTrue(row['hit1'])
        self.assertEqual(text, '需核实')
        self.assertFalse(row['fact'])

    def test_failures_and_negative_control_do_not_lower_answer_latency(self):
        rows = [
            dict(hit1=True, hit3=True, fact=True, outcome='ANSWERED', first=80, done=150, commits=10),
            dict(hit1=False, hit3=False, fact=True, outcome='FAILED', first=5, error=25, commits=4),
            dict(hit1=None, hit3=None, fact=None, outcome='NO_EVIDENCE', refs=[], first=2, done=3),
        ]
        result = summary(rows)
        self.assertEqual(result['failed'], 1)
        self.assertEqual(result['rejected'], 1)
        self.assertEqual(result['fact'], 1)
        self.assertEqual(result['done']['median_ms'], 150)
        self.assertEqual(result['first']['n'], 1)
        self.assertEqual(result['terminal']['n'], 3)
        self.assertEqual(result['commits']['median'], 7)
        self.assertEqual(result['targets'], dict(positive=2, first_le_3000=1, done_le_8000=1, both=1))

    def test_targets_include_boundary_and_use_commit_weighted_average(self):
        row = dict(hit1=True, hit3=True, fact=True, outcome='ANSWERED', first=3000, done=8000,
                   commits=2, commit_ms=1000, handoff_ms=9)
        result = summary([row, dict(row, first=3001, done=8001, commits=8, commit_ms=2000, handoff_ms=13)])
        self.assertEqual(result['targets']['both'], 1)
        self.assertEqual(result['mean_commit_ms'], 300)
        self.assertEqual(result['median_handoff_ms'], 11)
