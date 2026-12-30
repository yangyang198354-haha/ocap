import json
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import timedelta
from unittest.mock import patch, MagicMock

from django.db import connection, transaction
from django.test import SimpleTestCase, TransactionTestCase
from django.utils import timezone

from apps.cyber.contracts import Budget, current_budget
from apps.cyber.performance import ExecutionAudit, audited, validate_snapshot


class AuditFactsTests(SimpleTestCase):
    def audit(self, attempt=1):
        return ExecutionAudit(attempt=attempt, queued_at=timezone.now() - timedelta(seconds=2))

    def test_clock_duration_is_not_offset_and_missing_event_is_null(self):
        audit = self.audit()
        with patch('apps.cyber.performance.time.perf_counter', side_effect=[audit.started + 5, audit.started + 5, audit.started + 5.025]):
            row = audit.begin('lookup', stage='retrieve')
            audit.end(row)
        self.assertAlmostEqual(row['elapsed_ms'], 25)
        self.assertAlmostEqual(row['offset_ms'], 5000)
        audit.finish('FAILED')
        result = audit.snapshot()
        self.assertIsNone(result['first_event_ms'])
        self.assertIsNone(result['final_answer_ms'])
        self.assertAlmostEqual(result['total_ms'], result['queue_ms'] + result['execution_ms'], places=2)

    def test_explicit_financial_month_resolves_without_classifier(self):
        from apps.cyber.routing import route
        period = {'start': '2025-02-01', 'end': '2025-02-28'}
        response = json.dumps({'actions': [{'action': 'history', 'domain': 'finance_summary', 'time': period}]})
        with patch('apps.cyber.providers.chat', return_value=response) as classifier:
            plan = route('2025年2月财务情况', {}, Budget(time.monotonic() + 10))
        classifier.assert_not_called()
        self.assertEqual(plan.actions[0].domain, 'finance_summary')
        self.assertEqual(plan.actions[0].time, period)

    def test_classifier_result_reused_for_identical_question_context_and_day(self):
        from apps.cyber.routing import route, _CLASSIFIER_CACHE
        _CLASSIFIER_CACHE.clear()
        response = json.dumps({'actions': [{'action': 'search', 'domain': 'public_info', 'query': '阿尔法贝塔', 'confidence': 0.95}]})
        try:
            with patch('apps.cyber.providers.chat', return_value=response) as classifier:
                first = route('阿尔法贝塔伽马德尔塔', {}, Budget(time.monotonic() + 10))
                second = route('阿尔法贝塔伽马德尔塔', {}, Budget(time.monotonic() + 10))
            self.assertEqual(classifier.call_count, 1)
            self.assertEqual(first.actions[0].query, second.actions[0].query)
        finally:
            _CLASSIFIER_CACHE.clear()

    def test_low_confidence_classifier_output_is_not_cached(self):
        from apps.cyber.routing import route, _CLASSIFIER_CACHE, RouteResolutionError
        _CLASSIFIER_CACHE.clear()
        response = json.dumps({'actions': [{'action': 'search', 'domain': 'public_info', 'query': '低置信度', 'confidence': 0.3}]})
        try:
            with patch('apps.cyber.providers.chat', return_value=response) as classifier:
                with self.assertRaises(RouteResolutionError):
                    route('欧米伽西格玛德尔塔', {}, Budget(time.monotonic() + 30))
                calls = classifier.call_count
                with self.assertRaises(RouteResolutionError):
                    route('欧米伽西格玛德尔塔', {}, Budget(time.monotonic() + 30))
                self.assertEqual(classifier.call_count, calls * 2)
        finally:
            _CLASSIFIER_CACHE.clear()

    def test_parent_links_cancel_and_parallel_contexts_are_isolated(self):
        audit = self.audit(attempt=2)
        def task(index):
            with audit.operation('delegate', stage='expert', task_id=f't{index}', actor='legal') as row:
                with audit.operation('child') as child:
                    self.assertEqual(child['parent_id'], row['id'])
                    self.assertEqual(child['actor'], 'legal')
                    return row['id']
        with ThreadPoolExecutor(max_workers=2) as pool:
            ids = [f.result() for f in [pool.submit(copy_context().run, task, i) for i in (1, 2)]]
        self.assertEqual(len(set(ids)), 2)
        with self.assertRaisesMessage(ValueError, 'CANCELLED'):
            with audit.operation('cancel'):
                raise ValueError('CANCELLED')
        audit.finish('CANCELLED')
        self.assertEqual(audit.operations[-1]['status'], 'CANCELLED')
        self.assertTrue(all(r['ended_at'] for r in audit.operations))
        self.assertIsNone(audit.snapshot()['queue_ms'])

    def test_sql_groups_preserve_totals_failures_and_hide_private_values(self):
        audit = self.audit()
        for value in (1, 2, 3):
            audit.sql(f"SELECT * FROM cyber_document WHERE name='PRIVATE_MARKER' AND id={value}", many=False, seconds=.001, failed=value == 3, vendor='sqlite')
        data = audit.snapshot()
        self.assertEqual(data['sql']['count'], 3)
        self.assertEqual(len(data['sql']['groups']), 1)
        self.assertEqual(data['sql']['groups'][0]['failures'], 1)
        self.assertNotIn('PRIVATE_MARKER', json.dumps(data))
        self.assertTrue(validate_snapshot(data))
        data['operations'].append({'raw': 'PRIVATE_MARKER'})
        self.assertFalse(validate_snapshot(data))

    def test_limits_keep_sql_conservation_and_mark_operation_loss(self):
        audit = self.audit()
        audit.MAX_SQL_GROUPS = 2
        audit.MAX_OPERATIONS = 2
        for index in range(5):
            audit.sql(f'SELECT col_{index} FROM cyber_document', many=True, seconds=.001, failed=False, vendor='sqlite')
            with audit.operation('lookup'):
                pass
        audit.finish('COMPLETE')
        result = audit.snapshot()
        self.assertEqual(sum(r['count'] for r in result['sql']['groups']), 5)
        self.assertEqual(result['sql']['overflow_count'], 3)
        self.assertEqual(result['limits']['operations_dropped'], 3)
        self.assertEqual(sum(r['batch_count'] for r in result['sql']['groups']), 5)

    def test_react_sql_groups_above_legacy_cap_keep_source_attribution(self):
        audit = self.audit()
        for index in range(400):
            audit.sql(f'SELECT col_{index} FROM cyber_document', many=False,
                      seconds=.001, failed=False, vendor='sqlite')
        result = audit.snapshot()
        self.assertEqual(result['sql']['overflow_count'], 0)
        self.assertEqual(len(result['sql']['groups']), 400)
        self.assertEqual(sum(r['count'] for r in result['sql']['groups']), 400)
        self.assertTrue(validate_snapshot(result))

    def test_closed_diagnostic_buffer_needs_no_database_roundtrip(self):
        from apps.cyber.observability import record_diagnostic
        audit=self.audit()
        budget=Budget(time.monotonic()+10,audit=audit)
        budget.question_id='request-1'
        budget.diagnostic_sink=MagicMock()
        token=current_budget.set(budget)
        try:
            record_diagnostic('request-1',attempt=1,detail={'kind':'stage','stage':'expert','status':'COMPLETE'})
            budget.diagnostic_sink.assert_called_once()
            with self.assertRaisesMessage(ValueError,'OBSERVABILITY_SCHEMA_INVALID'):
                record_diagnostic('request-1',attempt=1,detail={'kind':'stage','status':'COMPLETE','raw':'secret'})
        finally: current_budget.reset(token)

    def test_stream_closes_on_early_consumer_close_without_storing_content(self):
        audit = self.audit()
        budget = Budget(time.monotonic() + 10, audit=audit)
        token = current_budget.set(budget)
        @audited('provider_request')
        def chunks():
            yield 'PRIVATE_CONTENT'
            yield 'MORE'
        try:
            stream = chunks()
            self.assertEqual(next(stream), 'PRIVATE_CONTENT')
            stream.close()
        finally:
            current_budget.reset(token)
        self.assertIsNotNone(audit.operations[0]['ended_at'])
        self.assertEqual(audit.operations[0]['status'], 'CANCELLED')
        self.assertNotIn('PRIVATE_CONTENT', json.dumps(audit.snapshot()))

    def test_only_dispatched_transport_records_model_and_request_count(self):
        from apps.cyber import providers
        audit = self.audit()
        budget = Budget(time.monotonic() + 10, audit=audit)
        token = current_budget.set(budget)
        response = MagicMock(status_code=200)
        response.iter_content.return_value = [b'{"choices":[{"message":{"content":"ok"}}]}']
        session = MagicMock()
        session.__enter__.return_value = session
        session.post.return_value.__enter__.return_value = response
        config = {'base_url': 'https://provider.example/v1', 'model': 'test-model', 'api_key': 'PRIVATE_KEY'}
        try:
            with patch.object(providers, 'provider_config', return_value=config), patch.object(providers, 'get_provider_config', return_value={'hosts': 'provider.example'}), patch.object(providers.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('8.8.8.8', 443))]), patch.object(providers.requests, 'Session', return_value=session):
                self.assertEqual(providers.chat([{'role': 'user', 'content': 'PRIVATE_PROMPT'}]), 'ok')
                response.status_code = 429
                with self.assertRaises(providers.ProviderError):
                    providers.chat([])
            with patch.object(providers, 'provider_config', return_value=config), patch.object(providers, 'get_provider_config', return_value={'hosts': ''}):
                with self.assertRaises(providers.ProviderError):
                    providers.chat([])
        finally:
            current_budget.reset(token)
        data = audit.snapshot()
        self.assertEqual(data['counters']['external_requests'], 2)
        self.assertEqual(data['counters']['model_requests'], 2)
        self.assertEqual(data['operations'][0]['model'], 'test-model')
        self.assertEqual(data['operations'][1]['status'], 'FAILED')
        self.assertFalse(data['operations'][2]['dispatched'])
        self.assertNotIn('model', data['operations'][2])
        self.assertNotIn('PRIVATE_', json.dumps(data))
        self.assertTrue(validate_snapshot(data))


class AuditSqlTests(TransactionTestCase):
    def test_worker_connections_are_measured_independently_without_duplicates(self):
        from django.db import connections
        audit = ExecutionAudit(attempt=1, queued_at=timezone.now())
        budget = Budget(time.monotonic() + 10, audit=audit)
        def worker():
            try:
                with budget.measure_sql(), budget.measure_sql():
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT 1')
                        return cursor.fetchone()[0]
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(worker) for _ in range(2)]
            self.assertEqual([f.result() for f in futures], [1, 1])
        self.assertEqual(audit.snapshot()['sql']['count'], 2)

    def test_nested_sql_capture_counts_once_and_observes_commit_rollback(self):
        audit = ExecutionAudit(attempt=1, queued_at=timezone.now())
        budget = Budget(time.monotonic() + 10, audit=audit)
        with budget.measure_sql():
            with budget.measure_sql():
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT %s', ['PRIVATE_PARAMETER'])
                        self.assertEqual(cursor.fetchone()[0], 'PRIVATE_PARAMETER')
            try:
                with transaction.atomic():
                    raise ValueError('rollback')
            except ValueError:
                pass
        result = audit.snapshot()
        # Transaction control is separate from the single SELECT.
        self.assertEqual(result['sql']['count'], 1)
        self.assertEqual(result['sql']['transactions']['begin']['count'], 2)
        self.assertEqual(result['sql']['transactions']['commit']['count'], 1)
        self.assertEqual(result['sql']['transactions']['rollback']['count'], 1)
        self.assertNotIn('PRIVATE_PARAMETER', json.dumps(result))
        self.assertFalse(connection.execute_wrappers)
