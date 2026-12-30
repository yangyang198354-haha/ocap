"""GROUP_D: real ORM, search and worker state boundaries, external providers faked."""
import json
import re
import struct
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from django.test import tag
from django.urls import resolve
from django.utils import timezone
from apps.cyber.models import CyberDocument, CyberChunk, CyberJob, CyberQuestion
from apps.cyber.jobs import claim_job
from apps.cyber.orchestrator import coordinate
from apps.cyber.rag import search
from apps.residency.models import Membership
from tests.support import ApiTestBase


@tag('integration')
class CyberBoundaryTests(ApiTestBase):
    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    def test_colloquial_recall_and_irrelevant_moderate_vectors(self, *_):
        doc = self.chunk('GENERAL', (.58, .815), '装修施工限工作日上午进行。')
        doc.title = '装修须知'
        doc.save()
        self.chunk('GENERAL', (.75, .661), '请保持楼道畅通。')
        self.assertEqual([hit.document_id for hit in search('室内装潢几点能开工？', 'GENERAL')], [doc.pk])
        self.assertEqual(search('火星基地在哪里建造？', 'GENERAL'), [])

    def setUp(self):
        super().setUp()
        self.user, self.token = self.make_user()
        from apps.registry.models import RegistryUnit
        unit = RegistryUnit.objects.create(specific_part='cyber-test-unit')
        self.membership = Membership.objects.create(user=self.user, unit=unit, role='OWNER', source='REGISTRY')

    def question(self):
        return CyberQuestion.objects.create(user=self.user, question='法律案件问题', notice_version='2026-12-04', client_request_id=uuid.uuid4())

    def chunk(self, kind, vector, text):
        doc = CyberDocument.objects.create(title=kind, kind=kind, active=True, state='READY')
        CyberChunk.objects.create(document=doc, revision=1, chunk_no=0, text=text, locator='page:1', embedding=struct.pack('<ff', *vector), dimension=2, model_fingerprint='test')
        return doc

    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    def test_title_and_text_recall_below_cosine_cutoff_preserves_strong_paraphrase(self, *_):
        relevant = self.chunk('GENERAL', (.6, .8), '快递柜取件超时后退回。')
        relevant.title = '快递柜取件规则'
        relevant.save()
        other = self.chunk('GENERAL', (.7, .714), '大堂清洁规则。')
        synonym = self.chunk('GENERAL', (.9, .436), '逾期包裹退回派送站。')
        hits = search('请问快递柜取件规则是什么？', kind='GENERAL')
        self.assertEqual([hit.document_id for hit in hits], [relevant.pk, synonym.pk])
        self.assertNotIn(other.pk, [hit.document_id for hit in hits])
        self.assertLess(hits[0].cosine, .65)
        self.assertEqual(hits[0].coverage, 1)

    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    @patch('apps.cyber.privacy.chat', return_value='{"complete":true,"entities":[]}')
    @patch('apps.cyber.providers.chat', return_value='根据证据，尚待确认。')
    def test_tc_int_001_experts_retrieve_own_kind(self, chat, privacy_chat, *_):
        """US-403,404,405 / AC-427-01,428-01,429-01: category evidence survives global top5 competition."""
        def bounded_reply(messages, reply):
            self.assertLessEqual(len(json.dumps(messages, ensure_ascii=False)), 16000)
            return reply
        chat.side_effect = lambda messages: bounded_reply(messages, '根据证据，尚待确认。')
        privacy_chat.side_effect = lambda messages: bounded_reply(messages, '{"complete":true,"entities":[]}')
        for index in range(5):
            self.chunk('GENERAL', (1., 0.), (f'历史资料{index}'+'证'*800)[:800])
        for _ in range(5):
            self.chunk('CASE', (.9, .1), ('唯一案件事实：尚未判决'+'证'*800)[:800])
            self.chunk('LAW', (.8, .2), ('唯一法律事实：应当依法表决'+'证'*800)[:800])
        self.assertEqual(len(search('法律案件', kind='CASE')), 5)
        self.assertEqual(len(search('法律案件', kind='LAW')), 5)
        results = {row.expert: row.status for row in coordinate(self.user, '法律案件'+'问'*1990, uuid.uuid4())}
        self.assertEqual(results['案件'], 'OK', results)
        self.assertEqual(results['法律'], 'OK', results)

    def test_tc_int_002_ingest_exhaustion_visible(self):
        """US-412 / AC-436-02: exhausted lease must terminate visible document processing."""
        document = CyberDocument.objects.create(title='broken worker', kind='GENERAL')
        job = CyberJob.objects.create(kind='INGEST', object_id=str(document.pk), state='RUNNING', attempts=2, lease_until=timezone.now()-timedelta(seconds=1))
        claim_job()
        job.refresh_from_db(); document.refresh_from_db()
        self.assertEqual(job.state, 'FAILED')
        self.assertEqual(document.state, 'FAILED')

    def test_tc_int_003_question_exhaustion_visible(self):
        """US-401,416 / AC-425-02,440-02: exhausted worker cannot leave question running forever."""
        question = self.question()
        question.state = 'RUNNING'; question.save()
        CyberJob.objects.create(kind='QUESTION', object_id=str(question.pk), state='RUNNING', attempts=2, lease_until=timezone.now()-timedelta(seconds=1))
        claim_job(); question.refresh_from_db()
        self.assertEqual(question.state, 'FAILED')

    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    def test_tc_int_004_revoked_revision_invisible(self, *_):
        """US-414 / AC-438-01: replacement and deletion revoke old search results."""
        doc = self.chunk('GENERAL', (1., 0.), '旧事实')
        self.assertEqual([h.text for h in search('事实')], ['旧事实'])
        doc.revision = 2; doc.save()
        self.assertEqual(search('事实'), [])
        doc.revision = 1; doc.active = False; doc.save()
        self.assertEqual(search('事实'), [])

    @patch('apps.cyber.providers.embed')
    def test_tc_int_005_ineligible_no_provider_call(self, embed):
        """US-408,409 / AC-432-03,433-03: actual bearer HTTP refuses revoked identity."""
        self.membership.ended_at = timezone.now(); self.membership.save()
        response = self.api('post', '/cyber/inquiries', {'inquiry':'案件', 'notice_version':'2026-12-04', 'client_request_id':str(uuid.uuid4())}, token=self.token)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(CyberJob.objects.count(), 0)
        embed.assert_not_called()

    def test_tc_int_006_web_client_routes_resolve(self):
        """US-408,409,411,412,414,416,418 / API contract: parse real client calls and resolve method/path."""
        root = Path(__file__).resolve().parents[3]
        # The no-AI mini program excludes these routes. Keep the web API contract.
        relative = 'frontend/src/shared/api.js'
        source = (root / relative).read_text(encoding='utf-8')
        calls = re.findall(r'\b(get|post|patch|delete)\([\'`"]([^\'`"]*cyber/[^\'`"]*)[\'`"]', source)
        self.assertGreaterEqual(len(calls), 10)
        for method, route in calls:
            replacement = '1' if '/documents/' in route or '/folders/' in route else str(uuid.uuid4())
            route = re.sub(r'\$\{[^}]+\}', replacement, route)
            view = resolve('/api/v1' + route).func.view_class
            self.assertTrue(hasattr(view, method), (relative, route, method))

        relative = 'frontend/src/shared/cyberStream.js'
        source = (root / relative).read_text(encoding='utf-8')
        paths = re.findall(r'apiUrl\(`([^`]*cyber/[^`]*)`\)', source)
        self.assertEqual(len(paths), 1, relative)
        for path in paths:
            path = re.sub(r'\$\{[^}]+\}', str(uuid.uuid4()), path)
            view = resolve('/api/v1' + path.split('?')[0]).func.view_class
            self.assertTrue(hasattr(view, 'get'), relative)
        self.assertIn('fetch(apiUrl(', source)  # fetch defaults to GET

    def test_tc_int_007_empty_and_idempotent_cancel(self):
        """US-410,417 / AC-434-01,02,441-01: blank refused; cancel preserves independent RISK."""
        payload = {'inquiry':'  ', 'notice_version':'2026-12-04', 'client_request_id':str(uuid.uuid4())}
        self.assertEqual(self.api('post', '/cyber/inquiries', payload, token=self.token).status_code, 400)
        self.assertEqual(CyberQuestion.objects.count(), 0)
        payload['inquiry'] = '正常批评业委会'
        first = self.api('post', '/cyber/inquiries', payload, token=self.token)
        second = self.api('post', '/cyber/inquiries', payload, token=self.token)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data['id'], second.data['id'])
        self.assertEqual(CyberJob.objects.count(), 1)
        response = self.api('post', f"/cyber/inquiries/{first.data['id']}/disconnect", token=self.token)
        self.assertEqual(response.data['state'], 'CANCELLED')
        self.assertFalse(CyberJob.objects.filter(kind='RISK').exists()) # no reviewed delivery to analyse
        self.assertEqual(CyberJob.objects.get(kind='QUESTION').state, 'CANCELLED')

    def test_tc_int_008_retention_cascade(self):
        """US-416,417 / AC-440-04,441-04: expiry invisibility and actual cascade cleanup."""
        from django.core.management import call_command
        from apps.cyber.models import CyberRisk, CyberEvent
        question = self.question()
        CyberRisk.objects.create(question=question, state='NO_SIGNAL')
        CyberEvent.objects.create(question=question, seq=1, type='delta', payload={'text':'片段'})
        CyberJob.objects.create(kind='RISK', object_id=str(question.pk))
        CyberQuestion.all_objects.filter(pk=question.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertFalse(CyberQuestion.objects.filter(pk=question.pk).exists())
        call_command('cleanup_cyber')
        self.assertFalse(CyberQuestion.all_objects.filter(pk=question.pk).exists())
        self.assertEqual(CyberRisk.objects.count(), 0)
        self.assertEqual(CyberEvent.objects.count(), 0)
        self.assertEqual(CyberJob.objects.count(), 0)

    def test_tc_int_009_claim_acl_and_no_audit_skill(self):
        """US-406,407,416 / AC-430-01,431-01,431-03,440-03: own-only actual ORM adapter."""
        from apps.claims.models import Claim
        from apps.cyber.skills import query_skill
        other, _ = self.make_user()
        own = Claim.objects.create(submitter=self.user, type='REIMBURSEMENT', amount='12.30', reason='本人资料')
        Claim.objects.create(submitter=other, type='REIMBURSEMENT', amount='99', reason='他人秘密')
        before = list(Claim.objects.values())
        rows = query_skill(self.user, 'my_claims', '')
        self.assertEqual([row['id'] for row in rows], [own.pk])
        self.assertEqual(rows[0]['reason'], '本人资料')
        self.assertEqual(list(Claim.objects.values()), before)
        with self.assertRaises(ValueError):
            query_skill(self.user, 'cyber_audits', '')
        self.assertEqual(self.api('get', '/admin/cyber/audits', token=self.token).status_code, 403)

    def test_tc_int_010_review_admin_only(self):
        """US-418 / AC-442-01,02: real review persistence and member denial."""
        from apps.cyber.models import CyberRisk
        question = self.question()
        risk = CyberRisk.objects.create(question=question, state='SUSPECTED', type='疑似', evidence='案件', reason='推断')
        path = f'/admin/cyber/audits/{question.pk}/review'
        payload = {'result':'FALSE_POSITIVE', 'note':'正常批评'}
        self.assertEqual(self.api('patch', path, payload, token=self.token).status_code, 403)
        admin, token = self.make_admin()
        self.assertEqual(self.api('patch', path, payload, token=token).status_code, 200)
        risk.refresh_from_db()
        self.assertEqual(risk.review_result, 'FALSE_POSITIVE')
        self.assertEqual(risk.reviewer_id, admin.pk)
        self.assertEqual(risk.state, 'SUSPECTED')

    @patch('apps.cyber.providers.transcribe', return_value='查询公开信息')
    def test_tc_int_011_asr_actual_multipart(self, transcribe):
        """US-411 / AC-435-01,02: native MP3 file contract and corrupt audio rejection."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        frame = bytes.fromhex('fffb9000') + b'\0' * 413
        response = self.upload('/cyber/transcriptions', {'audio':SimpleUploadedFile('voice.mp3', frame*40)}, {'notice_version':'2026-12-04'}, token=self.token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['text'], '查询公开信息')
        self.assertEqual(transcribe.call_args.args[1:], ('audio/mpeg', 'voice.mp3'))
        transcribe.reset_mock()
        response = self.upload('/cyber/transcriptions', {'audio':SimpleUploadedFile('voice.mp3', b'invalid')}, {'notice_version':'2026-12-04'}, token=self.token)
        self.assertEqual(response.status_code, 400)
        transcribe.assert_not_called()

    def test_tc_int_012_revocation_between_stream_events(self):
        """US-414,416 / AC-438-01,440-02: delete after sources prevents candidate delta delivery."""
        from apps.cyber.models import CyberEvent
        question = self.question()
        question.state = 'COMPLETE'; question.save()
        doc = self.chunk('CASE', (1., 0.), '事实')
        CyberEvent.objects.create(question=question, seq=1, type='sources', payload={'sources':[{'source_id':f'{doc.pk}:1', 'kind':'CASE', 'locator':'page:1', 'source_date':None}]})
        delta = CyberEvent.objects.create(question=question, seq=2, type='delta', payload={'text':'不应交付'})
        response = self.api('get', f'/cyber/inquiries/{question.pk}/response', token=self.token)
        stream = iter(response.streaming_content)
        self.assertIn(b'sources', next(stream))
        doc.active = False; doc.save()
        remaining = b''.join(stream)
        self.assertIn(b'SOURCE_REVOKED', remaining)
        self.assertNotIn('不应交付'.encode(), remaining)
        delta.refresh_from_db()
        self.assertIsNone(delta.emitted_at)
