import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import httpx
from django.test import SimpleTestCase

from apps.cyber import providers
from apps.cyber.async_provider import ProviderPool
from apps.cyber.contracts import Budget
from apps.cyber.graph import compiled_graph
from apps.cyber.runtime import Execution, current_execution
from apps.cyber.resident_worker import ResidentWorker, QuestionTask


CONFIG = {'model':'fake', 'base_url':'https://provider.example/v1', 'api_key':'private-key'}
ADDRESSES = [(2, 1, 6, '', ('8.8.8.8', 443))]


class ResidentProviderTests(SimpleTestCase):
    async def request(self, pool, function, *args):
        execution = Execution(asyncio.get_running_loop(), pool)
        token = current_execution.set(execution)
        try:
            with patch.object(providers, 'provider_config', return_value=CONFIG), patch.object(providers, 'get_provider_config', return_value={'hosts':'provider.example'}), patch.object(asyncio.get_running_loop(), 'getaddrinfo', new=AsyncMock(return_value=ADDRESSES)):
                return await asyncio.to_thread(function, *args)
        finally:
            current_execution.reset(token)

    async def test_client_reused_with_pinned_ip_sni_and_per_request_auth(self):
        requests = []
        async def respond(request):
            requests.append(request)
            return httpx.Response(200, json={'choices':[{'message':{'content':'回答'}}]})
        pool = ProviderPool(httpx.MockTransport(respond))
        try:
            self.assertEqual(await self.request(pool, providers.chat, []), '回答')
            self.assertEqual(await self.request(pool, providers.chat, []), '回答')
            self.assertEqual(len(pool.clients), 1)
            for request in requests:
                self.assertEqual(request.url.host, '8.8.8.8')
                self.assertEqual(request.headers['host'], 'provider.example')
                self.assertEqual(request.extensions['sni_hostname'], 'provider.example')
                self.assertEqual(request.headers['authorization'], 'Bearer private-key')
        finally:
            await pool.aclose()

    async def test_stream_delivers_reasoning_and_content_before_done(self):
        body = '\n\n'.join('data: '+json.dumps({'choices':[{'delta':delta}]}) for delta in [
            {'reasoning_content':'检查材料'}, {'content':'回答第一段'}, {'content':'回答第二段'}]) + '\n\ndata: [DONE]\n\n'
        pool = ProviderPool(httpx.MockTransport(lambda _: httpx.Response(200, content=body.encode())))
        thinking = []
        token = providers.current_reasoning.set(thinking.append)
        budget = Budget(time.monotonic()+10)
        try:
            result = await self.request(pool, lambda: list(providers.chat_stream([], budget=budget)))
            self.assertEqual(result, ['回答第一段', '回答第二段'])
            self.assertEqual(thinking, ['检查材料'])
        finally:
            providers.current_reasoning.reset(token)
            await pool.aclose()

    async def test_cancel_waiting_headers_cancels_http_without_affecting_next_question(self):
        started = asyncio.Event()
        closed = asyncio.Event()
        requests = []
        async def respond(request):
            requests.append(request)
            if len(requests) > 1:
                return httpx.Response(200, json={'choices':[{'message':{'content':'next answer'}}]})
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                closed.set()
        pool = ProviderPool(httpx.MockTransport(respond))
        execution = Execution(asyncio.get_running_loop(), pool)
        token = current_execution.set(execution)
        try:
            with patch.object(providers, 'provider_config', return_value=CONFIG), patch.object(providers, 'get_provider_config', return_value={'hosts':'provider.example'}), patch.object(asyncio.get_running_loop(), 'getaddrinfo', new=AsyncMock(return_value=ADDRESSES)):
                task = asyncio.create_task(asyncio.to_thread(providers.chat, []))
                await asyncio.wait_for(started.wait(), 2)
                execution.stop('CANCELLED')
                with self.assertRaisesRegex(ValueError, '^CANCELLED$'):
                    await asyncio.wait_for(task, 2)
                await asyncio.wait_for(closed.wait(), 2)
            fresh = Execution(asyncio.get_running_loop(), pool)
            fresh.check()
            self.assertIsNone(fresh.reason)
            self.assertEqual(await self.request(pool, providers.chat, []), 'next answer')
        finally:
            current_execution.reset(token)
            await pool.aclose()

    async def test_cancel_during_body_read_closes_stream(self):
        waiting, closed = asyncio.Event(), asyncio.Event()
        class Stream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield b'data: {"choices":[{"delta":{"content":"partial"}}]}\n\n'
                waiting.set()
                await asyncio.Event().wait()
            async def aclose(self):
                closed.set()
        pool = ProviderPool(httpx.MockTransport(lambda _: httpx.Response(200, stream=Stream())))
        execution = Execution(asyncio.get_running_loop(), pool)
        token = current_execution.set(execution)
        delivered = []
        def consume():
            for chunk in providers.chat_stream([], budget=Budget(time.monotonic()+10)):
                delivered.append(chunk)
        try:
            with patch.object(providers, 'provider_config', return_value=CONFIG), patch.object(providers, 'get_provider_config', return_value={'hosts':'provider.example'}), patch.object(asyncio.get_running_loop(), 'getaddrinfo', new=AsyncMock(return_value=ADDRESSES)):
                task = asyncio.create_task(asyncio.to_thread(consume))
                await asyncio.wait_for(waiting.wait(), 2)
                while not delivered:
                    await asyncio.sleep(.001)
                execution.stop('DEADLINE_EXCEEDED')
                with self.assertRaisesRegex(ValueError, 'DEADLINE_EXCEEDED'):
                    await asyncio.wait_for(task, 2)
                await asyncio.wait_for(closed.wait(), 2)
            self.assertEqual(delivered, ['partial'])
        finally:
            current_execution.reset(token)
            await pool.aclose()

    async def test_private_dns_and_redirects_fail_closed(self):
        pool = ProviderPool(httpx.MockTransport(lambda _: httpx.Response(302)))
        execution = Execution(asyncio.get_running_loop(), pool)
        token = current_execution.set(execution)
        try:
            with patch.object(providers, 'provider_config', return_value=CONFIG), patch.object(providers, 'get_provider_config', return_value={'hosts':'provider.example'}), patch.object(asyncio.get_running_loop(), 'getaddrinfo', new=AsyncMock(return_value=[(2,1,6,'',('127.0.0.1',443))])):
                with self.assertRaisesRegex(providers.ProviderError, 'PROVIDER_URL_REJECTED'):
                    await asyncio.to_thread(providers.chat, [])
            with self.assertRaisesRegex(providers.ProviderError, 'PROVIDER_HTTP_ERROR'):
                await self.request(pool, providers.chat, [])
        finally:
            current_execution.reset(token)
            await pool.aclose()

    async def test_cancelled_execution_does_not_schedule_next_model_call(self):
        execution = Execution(asyncio.get_running_loop(), None)
        execution.stop('DEADLINE_EXCEEDED')
        token = current_execution.set(execution)
        try:
            with patch.object(providers, '_request') as request:
                with self.assertRaisesRegex(ValueError, 'DEADLINE_EXCEEDED'):
                    await asyncio.to_thread(lambda: list(providers.chat_stream([], budget=Budget(time.monotonic()+10))))
                request.assert_not_called()
        finally:
            current_execution.reset(token)


class ResidentSchedulerTests(SimpleTestCase):
    async def test_claim_deadlock_defers_only_the_claim_and_keeps_other_tasks(self):
        from django.db import OperationalError
        from apps.cyber.resident_worker import try_claim
        for code in (1213, 1205):
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=[
                    OperationalError(code, 'private'), ['claimed']])) as db:
                with self.assertLogs('apps.cyber.resident_worker', level='WARNING') as logs:
                    self.assertIsNone(await try_claim(Mock()))
                self.assertNotIn('private', ''.join(logs.output))
                self.assertEqual(await try_claim(Mock()), ['claimed'])
                self.assertEqual(db.await_count, 2)
        with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=OperationalError(2006))):
            with self.assertRaises(OperationalError):
                await try_claim(Mock())

    async def test_dual_limit_cancel_and_drain_are_per_job(self):
        worker = ResidentWorker(limit=2)
        loop = asyncio.get_running_loop()
        for key in (1, 2):
            job = SimpleNamespace(pk=key, attempts=1)
            worker.questions[key] = QuestionTask(job, Execution(loop, worker.pool),
                asyncio.create_task(asyncio.Event().wait()), time.monotonic()+90, time.monotonic())
        first, other = worker.questions.values()
        try:
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=[
                    (SimpleNamespace(state='CANCELLED'), True), None,
                    (SimpleNamespace(state='RUNNING'), True)])) as db:
                await worker.admit_questions(True)
                db.assert_not_awaited()
                await worker.poll_question()
            self.assertEqual(first.execution.reason, 'CANCELLED')
            self.assertIsNone(other.execution.reason)
            first.task.cancel()
            other.task.cancel()
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock()) as db:
                await worker.stop_questions()
                self.assertEqual(db.await_count, 2)
            self.assertEqual(other.execution.reason, 'CANCELLED')
        finally:
            for item in (first, other):
                item.task.cancel()
            await asyncio.gather(first.task, other.task, return_exceptions=True)
            await worker.pool.aclose()

    async def test_wake_reader_resumes_cursor_and_completed_task_skips_final_poll(self):
        worker = ResidentWorker()
        try:
            with patch('apps.cyber.live_stream.enabled', return_value=True), \
                    patch('apps.cyber.live_stream.wait_question_ready', return_value=('81-0', None)) as wait:
                await worker.idle_wait()
                await worker.idle_wait()
                self.assertEqual([call.args[0] for call in wait.call_args_list], ['0-0','81-0'])
            task = asyncio.create_task(asyncio.sleep(0, result=True))
            await task
            worker.questions[1] = QuestionTask(Mock(pk=1), Execution(asyncio.get_running_loop(), worker.pool),
                                           task, time.monotonic()+10, time.monotonic())
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock()) as database:
                await worker.poll_question()
                database.assert_not_awaited()
            self.assertFalse(worker.questions)
        finally:
            await worker.pool.aclose()

    async def test_expiry_requests_cancellation_without_killing_process(self):
        worker = ResidentWorker()
        execution = Execution(asyncio.get_running_loop(), worker.pool)
        task = asyncio.create_task(asyncio.Event().wait())
        job = SimpleNamespace(pk=1, attempts=1)
        worker.questions[1] = QuestionTask(job, execution, task, 0, time.monotonic())
        try:
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=[(SimpleNamespace(state='RUNNING'),True),None])) as database:
                await worker.poll_question()
            self.assertEqual(execution.reason, 'DEADLINE_EXCEEDED')
            self.assertIsNotNone(worker.questions[1].stopping_at)
            self.assertEqual(database.await_count, 2)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await worker.pool.aclose()

    async def test_lease_renews_and_old_owner_does_not_finalize(self):
        worker = ResidentWorker()
        task = asyncio.create_task(asyncio.Event().wait())
        execution = Execution(asyncio.get_running_loop(), worker.pool)
        worker.questions[1] = QuestionTask(Mock(pk=1), execution, task, time.monotonic()+100, 0)
        try:
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=[(SimpleNamespace(state='RUNNING'),True),True])) as database:
                await worker.poll_question()
            self.assertEqual(database.await_count,2)
            self.assertIsNone(execution.reason)
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(return_value=(SimpleNamespace(state='RUNNING'),False))) as database:
                await worker.poll_question()
            self.assertEqual(execution.reason, 'CANCELLED')
            self.assertEqual(database.await_count,1)
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await worker.pool.aclose()

    async def test_blocked_sync_node_is_quarantined_until_drained(self):
        worker = ResidentWorker()
        execution = Execution(asyncio.get_running_loop(), worker.pool)
        task = asyncio.create_task(asyncio.sleep(0))
        await task
        current = QuestionTask(Mock(), execution, task, 0, 0, stopping_at=0)
        worker.questions[current.job.pk] = current
        try:
            with execution.node():
                with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(return_value=(SimpleNamespace(state='CANCELLED'),False))):
                    await worker.poll_question()
                self.assertFalse(worker.questions)
                self.assertEqual(worker.quarantined, [current])
            self.assertFalse(execution.busy)
        finally:
            await worker.pool.aclose()

    async def test_expired_claim_never_starts_question_thread(self):
        worker = ResidentWorker()
        try:
            with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(return_value=(None,False))):
                await worker.start_question(SimpleNamespace(object_id='expired'))
            self.assertFalse(worker.questions)
        finally:
            await worker.pool.aclose()

    async def test_idle_worker_closes_pool_and_maintenance_failure_is_isolated(self):
        worker = ResidentWorker()
        with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=lambda fn,*a,**kw: [] if fn.__name__ == 'claim_questions' else None)), patch.object(worker.pool, 'aclose', new=AsyncMock()) as close, patch.object(asyncio.get_running_loop(), 'add_signal_handler') as signals:
            await worker.run(once=True)
            close.assert_awaited_once()
            # Django runs async tests on a background loop, matching embedded execution.
            signals.assert_not_called()
        with patch('apps.cyber.resident_worker.db_call', new=AsyncMock(side_effect=RuntimeError('private diagnostic'))):
            with self.assertLogs('apps.cyber.resident_worker', level='WARNING') as logs:
                await worker.maintenance()
        self.assertIn('MAINTENANCE_FAILED', ''.join(logs.output))
        self.assertNotIn('private diagnostic', ''.join(logs.output))

    def test_graph_reused_without_capturing_question_context(self):
        self.assertIs(compiled_graph(), compiled_graph())
