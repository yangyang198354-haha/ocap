import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

import httpx
from django.test import SimpleTestCase

from apps.cyber import providers
from apps.cyber.async_provider import ProviderPool
from apps.cyber.contracts import Budget, current_budget
from apps.cyber.runtime import Execution, current_execution
from tests.unit.test_cyber_resident import ResidentProviderTests


class RetryTests(SimpleTestCase):
    request = ResidentProviderTests.request

    async def run_request(self, handler, *, budget=None, streaming=False):
        budget = budget or Budget(time.monotonic()+60, llm_remaining=6)
        pool = ProviderPool(httpx.MockTransport(handler))
        token = current_budget.set(budget)
        try:
            function = (lambda: list(providers.chat_stream([], budget=budget))) if streaming else (lambda: providers.chat([]))
            return await self.request(pool, function)
        finally:
            current_budget.reset(token)
            await pool.aclose()

    async def test_transient_503_retries_once_using_original_budget(self):
        requests = []
        budget = Budget(time.monotonic()+60, llm_remaining=6)
        deadline = budget.deadline_monotonic
        def handler(request):
            requests.append(request)
            return httpx.Response(503) if len(requests)==1 else httpx.Response(200,json={'choices':[{'message':{'content':'recovered'}}]})
        self.assertEqual(await self.run_request(handler,budget=budget), 'recovered')
        self.assertEqual(len(requests),2)
        self.assertEqual(budget.llm_remaining,4)
        self.assertEqual(budget.deadline_monotonic,deadline)
        self.assertEqual(budget.timings()['provider_retry'][1],1)
        self.assertEqual(budget.timings()['provider_headers'][1],2)

    async def test_retry_is_bounded_and_auth_or_other_4xx_never_retry(self):
        for status, count in [(500,2),(429,2),(400,1),(401,1),(403,1),(501,1)]:
            calls=[]
            def handler(request):
                calls.append(request)
                return httpx.Response(status,headers={'Retry-After':'0'})
            with self.subTest(status=status):
                with self.assertRaises(providers.ProviderError):
                    await self.run_request(handler)
                self.assertEqual(len(calls),count)

    async def test_partial_thinking_prevents_replay_even_after_connect_error(self):
        calls=[]
        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"choices":[{"delta":{"reasoning_content":"partial"}}]}\n\n'
                raise httpx.ConnectError('private upstream detail')
        def handler(request):
            calls.append(request)
            return httpx.Response(200,stream=Stream())
        with self.assertRaisesRegex(providers.ProviderError, '^PROVIDER_UNAVAILABLE$'):
            await self.run_request(handler,streaming=True)
        self.assertEqual(len(calls),1)

    async def test_no_retry_without_call_or_time_budget(self):
        for seconds,calls_left in [(9,6),(60,1)]:
            calls=[]
            def handler(request):
                calls.append(request)
                return httpx.Response(503)
            budget=Budget(time.monotonic()+seconds,llm_remaining=calls_left)
            with self.assertRaisesRegex(providers.ProviderError,'PROVIDER_HTTP_ERROR'):
                await self.run_request(handler,budget=budget)
            self.assertEqual(len(calls),1)

    async def test_long_server_retry_after_date_is_not_shortened(self):
        from datetime import datetime, timezone, timedelta
        from email.utils import format_datetime
        calls=[]
        def handler(request):
            calls.append(request)
            return httpx.Response(503,headers={'Retry-After':format_datetime(datetime.now(timezone.utc)+timedelta(seconds=120))})
        with self.assertRaisesRegex(providers.ProviderError,'PROVIDER_HTTP_ERROR'):
            await self.run_request(handler)
        self.assertEqual(len(calls),1)

    async def test_backoff_can_be_cancelled_without_sending_second_request(self):
        seen=asyncio.Event()
        executions=[]
        calls=[]
        def handler(request):
            calls.append(request)
            executions.append(current_execution.get())
            seen.set()
            return httpx.Response(429,headers={'Retry-After':'5'})
        task=asyncio.create_task(self.run_request(handler))
        await asyncio.wait_for(seen.wait(),2)
        await asyncio.sleep(.02)
        executions[0].stop('CANCELLED')
        with self.assertRaisesRegex(ValueError,'CANCELLED'):
            await asyncio.wait_for(task,2)
        self.assertEqual(len(calls),1)


class BudgetAdmissionTests(SimpleTestCase):
    def test_parallel_generation_consumption_preserves_review_reserve(self):
        budget=Budget(time.monotonic()+60,llm_remaining=5)
        def consume(_):
            try:
                budget.consume('llm',reserve=3)
                return True
            except ValueError as error:
                self.assertEqual(str(error),'TASK_BUDGET_INSUFFICIENT')
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            result=list(pool.map(consume,range(4)))
        self.assertEqual(sum(result),2)
        self.assertEqual(budget.llm_remaining,3)

    def test_token_checks_do_not_poll_database_per_token_and_cancel_is_immediate(self):
        execution=Execution(None,None)
        token=current_execution.set(execution)
        callback=Mock(return_value=False)
        budget=Budget(200,check_cancelled=callback)
        try:
            with patch('apps.cyber.contracts.time.monotonic',return_value=100):
                for _ in range(1000):
                    budget.check()
                callback.assert_called_once()
                execution.stop('CANCELLED')
                with self.assertRaisesRegex(ValueError,'CANCELLED'):
                    budget.check()
        finally:
            current_execution.reset(token)

    def test_worker_reuses_mysql_connections_without_changing_sqlite(self):
        from django.db import connections
        from apps.cyber.resident_worker import configure_database_reuse
        configs={'mysql':{'ENGINE':'django.db.backends.mysql','CONN_MAX_AGE':0},
                 'sqlite':{'ENGINE':'django.db.backends.sqlite3','CONN_MAX_AGE':0}}
        with patch.object(connections,'settings',configs):
            configure_database_reuse()
        self.assertEqual(configs['mysql']['CONN_MAX_AGE'],60)
        self.assertTrue(configs['mysql']['CONN_HEALTH_CHECKS'])
        self.assertEqual(configs['sqlite']['CONN_MAX_AGE'],0)

    def test_generation_operation_keeps_fifteen_seconds_for_review(self):
        budget=Budget(time.monotonic()+60)
        token=current_budget.set(budget)
        reserve=providers.current_reserve.set(3)
        try:
            with patch.object(providers,'provider_config',return_value={'base_url':'https://provider.example','model':'fake','api_key':'fake'}), patch.object(providers,'get_provider_config',return_value={'hosts':'provider.example'}), patch.object(providers,'_resident_attempt_frames',return_value=iter([('content','ok')])) as attempt:
                self.assertEqual(list(providers._resident_frames(Mock(),'LLM','/chat/completions',{},streaming=True)),[('content','ok')])
            self.assertEqual(attempt.call_args.kwargs['deadline'],budget.deadline_monotonic-15)
        finally:
            current_budget.reset(token)
            providers.current_reserve.reset(reserve)
