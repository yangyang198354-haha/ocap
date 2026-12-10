"""Real resident transport/cancellation with in-memory HTTP responses only."""
import asyncio
import time

import httpx
from django.test import SimpleTestCase
from django.utils import timezone

from apps.cyber import providers
from apps.cyber.async_provider import ProviderPool
from apps.cyber.contracts import Budget, current_budget
from apps.cyber.performance import ExecutionAudit, validate_snapshot
from tests.unit import test_cyber_resident as fixtures


class ResidentTransportAuditTests(SimpleTestCase):
    request = fixtures.ResidentProviderTests.request

    async def test_real_stream_completes_and_records_transport_timings_without_content(self):
        import json
        content = b'data: {"choices":[{"delta":{"content":"PRIVATE_ANSWER"}}]}\n\ndata: [DONE]\n\n'
        pool = ProviderPool(httpx.MockTransport(lambda _: httpx.Response(200, content=content)))
        audit = ExecutionAudit(attempt=1, queued_at=timezone.now())
        budget = Budget(time.monotonic() + 30, audit=audit)
        token = current_budget.set(budget)
        try:
            self.assertEqual(await self.request(pool, lambda: list(providers.chat_stream([], budget=budget))), ['PRIVATE_ANSWER'])
        finally:
            current_budget.reset(token)
            await pool.aclose()
        audit.finish('COMPLETE')
        data = audit.snapshot()
        self.assertTrue(validate_snapshot(data))
        row = data['operations'][0]
        self.assertEqual(row['status'], 'COMPLETE')
        self.assertEqual(data['counters']['external_requests'], 1)
        self.assertTrue(all(row.get(key) is not None for key in ('dns_ms', 'headers_ms', 'first_delta_ms')))
        self.assertNotIn('PRIVATE_ANSWER', json.dumps(data))

    async def test_real_retry_counts_each_dispatched_request_and_keeps_model_identity(self):
        attempts = []
        async def respond(request):
            attempts.append(request)
            if len(attempts) == 1:
                return httpx.Response(503, headers={'retry-after': '0'})
            return httpx.Response(200, json={'choices': [{'message': {'content': 'answer'}}]})
        pool = ProviderPool(httpx.MockTransport(respond))
        audit = ExecutionAudit(attempt=1, queued_at=timezone.now())
        token = current_budget.set(Budget(time.monotonic() + 30, audit=audit))
        try:
            with audit.operation('delegate', stage='expert', task_id='t1', actor='legal'):
                self.assertEqual(await self.request(pool, providers.chat, []), 'answer')
        finally:
            current_budget.reset(token)
            await pool.aclose()
        audit.finish('COMPLETE')
        data = audit.snapshot()
        self.assertTrue(validate_snapshot(data))
        requests = [r for r in data['operations'] if r['kind'] == 'external_request']
        self.assertEqual(len(attempts), 2)
        self.assertEqual(data['counters']['external_requests'], 2)
        self.assertEqual(data['counters']['model_requests'], 2)
        self.assertEqual([r['status'] for r in requests], ['FAILED', 'COMPLETE'])
        self.assertTrue(all(r['actor'] == 'legal' and r['stage'] == 'expert' and r['model'] == 'fake' for r in requests))
        self.assertTrue(all(r.get('headers_ms') is not None for r in requests))
        self.assertEqual(len([d for d in data['decisions'] if d['code'] == 'provider_retry']), 1)

    async def test_cancellation_closes_dispatched_request_without_final_answer(self):
        from apps.cyber.runtime import Execution, current_execution
        from unittest.mock import patch, AsyncMock
        waiting = asyncio.Event()
        closed = asyncio.Event()
        async def respond(request):
            waiting.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()
        pool = ProviderPool(httpx.MockTransport(respond))
        execution = Execution(asyncio.get_running_loop(), pool)
        audit = ExecutionAudit(attempt=1, queued_at=timezone.now())
        budget_token = current_budget.set(Budget(time.monotonic() + 30, audit=audit))
        execution_token = current_execution.set(execution)
        try:
            with patch.object(providers, 'provider_config', return_value=fixtures.CONFIG), patch.object(providers, 'get_provider_config', return_value={'hosts': 'provider.example'}), patch.object(asyncio.get_running_loop(), 'getaddrinfo', new=AsyncMock(return_value=fixtures.ADDRESSES)):
                task = asyncio.create_task(asyncio.to_thread(providers.chat, []))
                await asyncio.wait_for(waiting.wait(), 2)
                execution.stop('CANCELLED')
                with self.assertRaisesRegex(ValueError, '^CANCELLED$'):
                    await asyncio.wait_for(task, 2)
                await asyncio.wait_for(closed.wait(), 2)
        finally:
            current_execution.reset(execution_token)
            current_budget.reset(budget_token)
            await pool.aclose()
        audit.finish('CANCELLED')
        data = audit.snapshot()
        self.assertTrue(validate_snapshot(data))
        self.assertEqual(data['counters']['external_requests'], 1)
        self.assertIsNone(data['final_answer_ms'])
        self.assertEqual(data['operations'][0]['status'], 'CANCELLED')
