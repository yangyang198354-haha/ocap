"""Independent US445/446/453/454 acceptance. External model only replaced."""
import json,time,tempfile,os
from pathlib import Path
from unittest.mock import patch
from django.test import SimpleTestCase,tag
from apps.cyber.routing import route,validate_route,RouteValidationError,RouteResolutionError
from apps.cyber.contracts import Budget
from apps.cyber.persona import load_profile,self_introduction,identity_terms
from apps.cyber.privacy import protect,PrivacyError
from apps.cyber.observability import diagnostic_details

@tag('unit')
class ObservabilityUnitTests(SimpleTestCase):
    def test_standalone_event_locks_buffer_before_question(self):
        from threading import Lock
        from types import SimpleNamespace
        from apps.cyber.observability import emit_process
        lock = Lock()
        buffer = SimpleNamespace(question_id='q', attempt=1, lock=lock)
        def db_write(*args, **kwargs):
            self.assertTrue(lock.locked())
            return 7
        with patch('apps.cyber.audit_buffer.current_buffer', return_value=buffer), \
                patch('apps.cyber.observability._emit_process',side_effect=db_write):
            self.assertEqual(emit_process('q', attempt=None, event={'kind':'tool'}), 7)
        self.assertFalse(lock.locked())

    def test_tc_unit_480_route_format_contract_categories(self):
        """US445/453 AC471-02/479-01."""
        for raw,code in [('not-json','ROUTE_FORMAT_INVALID'),('{"actions":[{"action":"alien","domain":"identity"}]}','ROUTE_CONTRACT_INVALID')]:
            with self.subTest(code=code),self.assertRaises(RouteValidationError) as caught:validate_route(raw)
            self.assertEqual(caught.exception.code,code)
    def test_tc_unit_481_route_bounded_correction_and_low_confidence(self):
        """US445 AC471-02: correction max2, low confidence not user ambiguity."""
        valid=json.dumps({'actions':[{'action':'search','domain':'public_info','query':'中房退场'}]})
        with patch('apps.cyber.providers.chat',side_effect=['invalid',valid]) as model:
            self.assertEqual(route('中房什么时候退场',{},Budget(time.monotonic()+10)).actions[0].action,'search')
            self.assertEqual(model.call_count,2)
        low=json.dumps({'actions':[{'action':'search','domain':'public_info','confidence':.2}]})
        with patch('apps.cyber.providers.chat',return_value=low) as model, self.assertRaisesMessage(RouteResolutionError,'ROUTE_UNRESOLVED'):
            route('业务查询',{},Budget(time.monotonic()+10))
        self.assertEqual(model.call_count,2)
    def test_tc_unit_482_identity_terms_survive_discovery(self):
        """US446 AC472-01: deterministic identity words not personal names."""
        profile=load_profile();text=self_introduction(profile)
        terms=identity_terms(profile,action='selfintro',candidate=text)
        with patch('apps.cyber.privacy.discover',return_value={'赛博':'相关主体1','赛博红枫':'相关主体2','赛博宇宙':'相关主体3'}),patch('apps.cyber.privacy.chat',return_value='{"safe":true}'):
            self.assertEqual(protect(text,{},[],source_text='你是谁',identity_terms=terms),text)
    def test_tc_unit_483_identity_does_not_allow_person_or_phone(self):
        """US446 NFUNC104 AC472-02/481-01."""
        with patch('apps.cyber.privacy.discover',return_value={}),patch('apps.cyber.privacy.chat',return_value='{"safe":true}'):
            masked=protect('我是赛博 13999994701',{},[],identity_terms={'赛博','赛博红枫'})
        self.assertNotIn('13999994701',masked)
        self.assertIn('139****4701',masked)
        with patch('apps.cyber.privacy.discover',return_value={'测试私人姓名':'相关主体1'}),patch('apps.cyber.privacy.chat',return_value='{"safe":true}'):
            anonymized=protect('我是赛博，测试私人姓名',{},[],source_text='你是谁',identity_terms={'赛博','赛博红枫'})
        self.assertNotIn('测试私人姓名',anonymized)
        self.assertIn('相关主体',anonymized)
    def test_tc_unit_484_diagnostic_unknown_key_closed(self):
        """US453 AC479-02: raw output must not project."""
        self.assertEqual(diagnostic_details({'version':1,'attempt':1,'kind':'stage','status':'FAILED','raw':'PRIVATE_MARKER'}),{})
    def test_tc_unit_485_diagnostic_nested_value_closed(self):
        """US453/454 AC479-02/481-01: malformed detail must reject rather than crash audit/export."""
        for key in ('field_path','output_shape','exception_class','location'):
            with self.subTest(key=key):
                self.assertEqual(diagnostic_details({'version':1,'attempt':1,'kind':'stage','status':'FAILED',key:['PRIVATE_MARKER']}),{})
    def test_tc_unit_486_log_age_does_not_extend_on_append(self):
        """US452 NFUNC106 AC481-03: 31-day creation still expires when mtime refreshed."""
        from apps.cyber.observation_logs import prune_observability_logs
        from django.utils import timezone
        from datetime import timedelta
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,{'CYBER_PRIVATE_ROOT':directory}):
            root=Path(directory)/'observability';root.mkdir()
            old=root/('events-'+(timezone.now()-timedelta(days=31)).strftime('%Y%m%d%H%M%S%f')+'.ndjson');old.write_text('{}\n')
            prune_observability_logs();self.assertFalse(old.exists())

    def test_tc_unit_487_code_nested_types_closed(self):
        """US453 AC479-02: falsy malformed codes also rejected."""
        for code in ([],{},False,''):
            with self.subTest(code=code):
                self.assertEqual(diagnostic_details({'version':1,'attempt':1,'kind':'stage','status':'FAILED','code':code}),{})

    def test_tc_unit_489_audit_batches_written_off_request_path_in_order(self):
        """过程事件/追踪改由后台单线程按序落库，收尾时同步补齐剩余批次。"""
        import threading
        from types import SimpleNamespace
        from apps.cyber import audit_buffer
        written=[];threads=[]
        buffer=audit_buffer.ExecutionBuffer('00000000-0000-0000-0000-000000000000',1,SimpleNamespace(snapshot=lambda:{'version':1}))
        def fake_write(body,ack):
            written.append(body['ordinal']);threads.append(threading.current_thread().name);ack()
        with patch.object(audit_buffer,'journal'),patch.object(audit_buffer,'write_batch',side_effect=fake_write),patch.object(buffer,'_background_allowed',return_value=True):
            for _ in range(3):
                buffer.events=[{'event':{},'detail':{},'occurred_at':''}];buffer.flush()
            buffer.events=[{'event':{},'detail':{},'occurred_at':''}];buffer.flush(final=True)
            buffer.close()
        self.assertEqual(written,[1,2,3,4])  # 提交顺序即落库顺序
        self.assertTrue(all(name.startswith('cyber-audit') for name in threads[:3]))  # 过程批次不在请求线程写
        self.assertEqual(threads[3],threading.current_thread().name)  # 收尾批次同步写完

    def test_tc_unit_488_log_file_count_bound(self):
        """US452 AC481-03: real sparse 8MiB files pruned to 8, 64MiB bound."""
        from apps.cyber.observation_logs import prune_observability_logs
        from django.utils import timezone
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,{'CYBER_PRIVATE_ROOT':directory}):
            root=Path(directory)/'observability';root.mkdir();stamp=timezone.now().strftime('%Y%m%d%H%M%S')
            for i in range(10):
                with (root/f'events-{stamp}{i:06d}.ndjson').open('wb') as f:f.truncate(8*1024*1024)
            prune_observability_logs();files=list(root.glob('*.ndjson'))
            self.assertEqual(len(files),8);self.assertLessEqual(sum(p.stat().st_size for p in files),64*1024*1024)
