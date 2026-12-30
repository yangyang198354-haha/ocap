import os
import tempfile
import time
import uuid
from unittest.mock import patch

from django.db import DatabaseError, connection, transaction
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.services import AccountService
from apps.cyber.audit_buffer import spool_root
from apps.cyber.delivery import DeliveryIntents, recover_deliveries
from apps.cyber.jobs import claim_job
from apps.cyber import live_stream
from apps.cyber.models import CyberEvent, CyberJob, CyberQuestion
from apps.registry.models import RegistryUnit
from apps.residency.models import Membership


class SSEDeliveryTests(TransactionTestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        for mock in (patch.dict(os.environ, {'CYBER_PRIVATE_ROOT': root.name}),
                     patch('apps.cyber.delivery.use_journal', return_value=True)):
            mock.start()
            self.addCleanup(mock.stop)
        self.user = User.objects.create(account_no='sse-journal', phone='13999999999')
        unit = RegistryUnit.objects.create(specific_part='sse-journal')
        Membership.objects.create(user=self.user, unit=unit, role='OWNER', source='REGISTRY')
        self.q = CyberQuestion.objects.create(user=self.user, question='test', state='COMPLETE',
            notice_version='test', client_request_id=uuid.uuid4())
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + AccountService.issue_token(self.user))

    def event(self, seq, kind):
        return CyberEvent.objects.create(question=self.q, seq=seq, type=kind, payload={'text':'test-payload'})

    def stream(self):
        return iter(self.client.get(f'/api/v1/cyber/inquiries/{self.q.pk}/response').streaming_content)

    def test_legacy_draft_is_redacted_without_a_delivery_receipt(self):
        self.event(1, 'process')
        self.event(2, 'draft')
        self.event(3, 'delta')
        stream = self.stream()
        with CaptureQueriesContext(connection) as queries:
            self.assertIn(b'process', next(stream))
            self.assertIn(b'progress', next(stream))
            self.assertFalse(self.q.events.filter(emitted_at__isnull=False).exists())
            self.assertEqual(len(list(spool_root().glob('*.sse'))), 1)
            self.assertIn(b'delta', next(stream))
        self.assertEqual(sum(q['sql']=='COMMIT' for q in queries), 1)
        self.assertFalse(list(spool_root().glob('*.sse')))
        self.assertEqual(self.q.events.filter(emitted_at__isnull=False).count(), 2)
        self.assertEqual(list(stream), [])

    def test_legacy_revision_and_failed_replay_keep_order_without_leaking_preview(self):
        import json
        self.event(1, 'thinking')
        self.event(2, 'delta')
        self.event(3, 'revision')
        self.q.events.filter(seq=3).update(payload={'text': 'approved'})
        data = [json.loads(frame.split(b'data: ')[1]) for frame in self.stream()]
        self.assertEqual([item['seq'] for item in data], [1, 2, 3])
        self.assertNotIn('test-payload', str(data))
        self.assertEqual(data[-1]['data']['text'], 'approved')
        CyberQuestion.objects.filter(pk=self.q.pk).update(state='FAILED')
        self.event(4, 'error')
        self.q.events.filter(seq=4).update(payload={'code':'OUTPUT_REJECTED'})
        frames = b''.join(self.stream())
        self.assertNotIn(b'approved', frames)
        self.assertNotIn(b'test-payload', frames)
        self.assertIn(b'OUTPUT_REJECTED', frames)

    def test_disconnect_and_revocation_do_not_mark_unsent_text(self):
        progress = self.event(1, 'process')
        draft = self.event(2, 'draft')
        stream = self.stream()
        self.assertIn(b'process', next(stream))
        User.objects.filter(pk=self.user.pk).update(status='DISABLED')
        self.assertIn(b'CYBER_INELIGIBLE', b''.join(stream))
        progress.refresh_from_db()
        draft.refresh_from_db()
        self.assertIsNotNone(progress.emitted_at)
        self.assertIsNone(draft.emitted_at)

    def test_recovery_after_rollback_and_concurrent_replay_keeps_first_intent(self):
        draft = self.event(1, 'draft')
        first = DeliveryIntents(self.q.pk)
        first.record([draft])
        path, _, stamp = first.pending[0]
        with transaction.atomic():
            first.flush()
            transaction.set_rollback(True)
        self.assertTrue(path.exists())
        second = DeliveryIntents(self.q.pk)
        second.record([draft])
        second.close()
        os.utime(path, (time.time()-120,)*2)
        recover_deliveries()
        draft.refresh_from_db()
        self.assertEqual(draft.emitted_at, stamp)
        self.assertFalse(path.exists())

    def test_no_journal_or_database_means_no_handoff(self):
        self.event(1, 'process')
        stream = self.stream()
        with patch('apps.cyber.delivery.write_signed', side_effect=OSError()), \
                patch.object(CyberEvent, 'save', side_effect=DatabaseError()):
            result = b''.join(stream)
        self.assertIn(b'STREAM_FAILED', result)
        self.assertNotIn(b'test-payload', result)

    def test_protected_content_stays_blocked_on_commit_failure(self):
        self.event(1, 'process')
        self.event(2, 'delta')
        stream = self.stream()
        self.assertIn(b'process', next(stream))
        with patch.object(connection, 'commit', side_effect=DatabaseError()):
            result = b''.join(stream)
        self.assertIn(b'STREAM_FAILED', result)
        self.assertNotIn(b'test-payload', result)
        self.assertTrue(list(spool_root().glob('*.sse')))

    def test_claim_and_question_state_change_commit_together(self):
        CyberQuestion.objects.filter(pk=self.q.pk).update(state='QUEUED')
        job = CyberJob.objects.create(kind='QUESTION', object_id=str(self.q.pk))
        with patch.object(CyberQuestion, 'save', side_effect=DatabaseError()), self.assertRaises(DatabaseError):
            claim_job('QUESTION')
        job.refresh_from_db()
        self.assertEqual((job.state, job.attempts), ('QUEUED', 0))
        self.assertEqual(claim_job('QUESTION').state, 'RUNNING')
        self.q.refresh_from_db()
        self.assertEqual(self.q.state, 'RUNNING')

    def test_reclaimed_lease_cannot_reuse_first_lookup_reservation(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.cyber.jobs import execute_job
        CyberQuestion.objects.filter(pk=self.q.pk).update(state='QUEUED', budget={'tools': 1})
        CyberJob.objects.create(kind='QUESTION', object_id=str(self.q.pk))
        first = claim_job('QUESTION', reserve_tool=True)
        CyberJob.objects.filter(pk=first.pk).update(lease_until=timezone.now()-timedelta(seconds=1))
        second = claim_job('QUESTION', reserve_tool=True)
        self.assertEqual(second.attempts, 2)
        self.assertFalse(hasattr(second, '_reserved_tool'))
        self.q.refresh_from_db()
        self.assertEqual(self.q.budget['tool_remaining'], 0)
        with patch('apps.cyber.orchestrator.answer') as answer:
            execute_job(first.pk, claimed=first)
            answer.assert_not_called()

    def test_wakeup_only_after_admission_commit_and_not_for_replay(self):
        from apps.cyber.conf import NOTICE_VERSION
        data = dict(inquiry='test', client_request_id=str(uuid.uuid4()), notice_version=NOTICE_VERSION)
        with patch.object(live_stream, 'notify_question_ready') as wake:
            with transaction.atomic():
                self.assertEqual(self.client.post('/api/v1/cyber/inquiries', data, format='json').status_code, 201)
                wake.assert_not_called()
                transaction.set_rollback(True)
            wake.assert_not_called()
            for _ in range(2):
                self.assertEqual(self.client.post('/api/v1/cyber/inquiries', data, format='json').status_code, 201)
            wake.assert_called_once()
            self.assertTrue(CyberQuestion.objects.filter(pk=wake.call_args.args[0]).exists())

    def test_wakeup_cursor_and_redis_outage_do_not_lose_database_queue(self):
        redis = self.enable_streams()
        live_stream.notify_question_ready(self.q.pk, time.time())
        marker = live_stream._marker(self.q.pk)
        pipe = redis.pipeline.return_value
        pipe.xadd.assert_called_once_with(live_stream.WAKE_STREAM, {'ready':marker}, maxlen=1, approximate=False)
        pipe.execute.assert_called_once()
        redis.xread.return_value = [('key', [('42-1', {'ready':'1'})])]
        cursor, wake = live_stream.wait_question_ready('41-0', .2)
        self.assertEqual((cursor, wake[0]), ('42-1', '1'))
        redis.xread.assert_called_once_with({live_stream.WAKE_STREAM:'41-0'}, count=1, block=200)
        redis.xread.return_value = []
        self.assertEqual(live_stream.wait_question_ready('42-1', .2), ('42-1', None))
        pipe.execute.side_effect = redis.xread.side_effect = OSError()
        live_stream.notify_question_ready(self.q.pk, time.time())
        with patch.object(live_stream.time, 'sleep') as sleep:
            self.assertEqual(live_stream.wait_question_ready('42-1', .2), ('0-0', None))
            sleep.assert_called_once_with(.2)

    def test_claim_two_distinct_sessions_one_commit_and_global_cap(self):
        from apps.cyber.jobs import claim_questions
        from apps.cyber.models import CyberSession
        sessions = [CyberSession.objects.create(user=self.user) for _ in range(3)]
        jobs = []
        for i in [0, 0, 1, 2]:
            q = CyberQuestion.objects.create(user=self.user, session=sessions[i], question='test',
                notice_version='test', client_request_id=uuid.uuid4(), budget={'tools': 2})
            jobs.append(CyberJob.objects.create(kind='QUESTION', object_id=str(q.pk)))
        with CaptureQueriesContext(connection) as queries:
            pair = claim_questions(2, limit=2, reserve_tool=True)
        self.assertEqual(sum(q['sql']=='COMMIT' for q in queries), 1)
        self.assertEqual([j.pk for j in pair], [jobs[0].pk, jobs[2].pk])
        self.assertTrue(all(j._reserved_tool and j._claim_times[-1] == 2 for j in pair))
        self.assertFalse(claim_questions(2, limit=2))
        CyberJob.objects.filter(pk=jobs[2].pk).update(state='COMPLETE')
        self.assertEqual([j.pk for j in claim_questions(2, limit=2)], [jobs[3].pk])
        self.assertIsNone(claim_job('QUESTION'))
        with self.assertRaises(ValueError):
            claim_questions(3, limit=3)

    def test_idle_lease_recovery_does_not_update_running_range(self):
        CyberJob.objects.create(kind='RISK', object_id=str(self.q.pk))
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(claim_job('RISK').kind, 'RISK')
        updates = [q['sql'] for q in queries if q['sql'].startswith('UPDATE')]
        self.assertEqual(len(updates), 1)
        self.assertNotIn('lease_until" <=', updates[0])

    def test_wakeup_timing_only_matches_own_marker_and_survives_redis_failure(self):
        from types import SimpleNamespace
        from datetime import timedelta
        redis = self.enable_streams()
        t = self.q.created_at
        times = tuple(t+timedelta(seconds=i) for i in (3,4,5))
        end = t+timedelta(seconds=6)
        run = SimpleNamespace(claim_times=(*times, 2), question_id=self.q.pk,
            last_wake=('other', t.timestamp()+2))
        redis.get.return_value = f'[{t.timestamp()}, {t.timestamp()+1}]'
        self.assertNotIn('wake_delay', live_stream.queue_timings(run,t,end))
        run.last_wake = (live_stream._marker(self.q.pk), t.timestamp()+2)
        metrics = live_stream.queue_timings(run,t,end)
        self.assertEqual(metrics['wake_delay'], (1,1))
        self.assertEqual(metrics['claim_wait'], (2,1))
        redis.get.side_effect = OSError()
        self.assertEqual(live_stream.queue_timings(run,t,end)['claim_commit'], (1,2))

    def enable_streams(self):
        self.q.state = 'RUNNING'
        self.q.save(update_fields=['state'])
        enabled = patch.object(live_stream, 'enabled', return_value=True)
        enabled.start()
        self.addCleanup(enabled.stop)
        client = patch.object(live_stream, '_client')
        redis = client.start().return_value
        self.addCleanup(client.stop)
        return redis

    def stage(self, text='masked'):
        with transaction.atomic():
            locked = CyberQuestion.objects.select_for_update().get(pk=self.q.pk)
            self.assertTrue(live_stream.stage_locked(locked, 'draft', {'text': text}))

    def test_stream_before_archive_resume_and_disconnect(self):
        redis = self.enable_streams()
        self.event(1, 'process')
        self.stage()
        pipe = redis.pipeline.return_value.__enter__.return_value
        token = pipe.xadd.call_args.args[1]['frame']
        self.assertNotIn('masked', token)
        self.assertEqual(pipe.xadd.call_args.kwargs['id'], '2-0')
        pipe.expire.assert_called_once_with(live_stream._key(self.q.pk), live_stream.TTL)
        redis.xread.return_value = [('key', [('2-0', {'frame': token})])]
        request = self.client.get(f'/api/v1/cyber/inquiries/{self.q.pk}/response?after=1')
        stream = iter(request.streaming_content)
        frame = next(stream)
        self.assertIn(b'progress', frame)
        self.assertNotIn(b'masked', frame)
        self.assertIsNone(self.q.events.get(seq=2).emitted_at)
        request.close()
        self.assertFalse(self.q.events.filter(seq=2, emitted_at__isnull=False).exists())
        self.assertFalse(list(spool_root().glob('*.live')))
        self.assertFalse(list(spool_root().glob('*.sse')))

    def test_stream_down_immediately_archives_in_order(self):
        redis = self.enable_streams()
        self.stage('first')
        redis.pipeline.side_effect = OSError()
        self.stage('second')
        self.assertEqual([e.payload['text'] for e in self.q.events.order_by('seq')], ['first', 'second'])
        self.assertFalse(list(spool_root().glob('*.live')))

    def test_crash_recovery_does_not_duplicate_rolled_back_frames(self):
        self.enable_streams()
        self.stage()
        with transaction.atomic():
            live_stream.archive_locked(self.q)
            self.assertEqual(self.q.events.count(), 1)
            transaction.set_rollback(True)
        self.assertEqual(self.q.events.count(), 0)
        for path in spool_root().glob('*.live'):
            os.utime(path, (time.time()-120,)*2)
        live_stream.recover_frames()
        live_stream.recover_frames()
        self.assertEqual(self.q.events.get().payload['text'], 'masked')
        self.assertFalse(list(spool_root().glob('*.live')))

    def test_stream_rejects_foreign_question_gap_and_tampered_content(self):
        redis = self.enable_streams()
        self.stage()
        token = redis.pipeline.return_value.__enter__.return_value.xadd.call_args.args[1]['frame']
        redis.xread.return_value = [('key', [('1-0', {'frame': token})])]
        self.assertIsNone(live_stream.read(uuid.uuid4(), 0))
        redis.xread.return_value = [('key', [('2-0', {'frame': token})])]
        self.assertIsNone(live_stream.read(self.q.pk, 0))
        redis.xread.return_value = [('key', [('1-0', {'frame': 'bad'})])]
        self.assertIsNone(live_stream.read(self.q.pk, 0))

    def test_checked_content_receipts_commit_with_done_and_risk(self):
        self.enable_streams()
        self.q.state = 'COMPLETE'
        self.q.save(update_fields=['state'])
        self.event(1, 'sources')
        self.event(2, 'delta')
        self.event(3, 'done')
        stream = self.stream()
        self.assertIn(b'sources', next(stream))
        self.assertIn(b'delta', next(stream))
        self.assertFalse(self.q.events.filter(emitted_at__isnull=False).exists())
        self.assertIn(b'done', next(stream))
        self.assertEqual(self.q.events.filter(emitted_at__isnull=False).count(), 3)
        self.assertTrue(CyberJob.objects.filter(kind='RISK', object_id=str(self.q.pk)).exists())
        self.assertFalse(list(spool_root().glob('*.sse')))

    def test_revocation_between_sources_and_delta_stops_stream(self):
        self.enable_streams()
        self.q.state = 'COMPLETE'
        self.q.save(update_fields=['state'])
        self.event(1, 'sources')
        self.event(2, 'delta')
        stream = self.stream()
        with patch('apps.cyber.sessions.valid_turn', side_effect=[True, False]):
            self.assertIn(b'sources', next(stream))
            self.assertIn(b'SOURCE_REVOKED', b''.join(stream))
        self.assertIsNone(self.q.events.get(seq=2).emitted_at)
