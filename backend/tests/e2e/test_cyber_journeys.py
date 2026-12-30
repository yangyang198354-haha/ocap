"""Offline application E2E: real HTTP, files, ORM, jobs, RAG, protection, SSE and audits.

Only network providers and the PDF child entry installing external OCR are faked.
Browser/WeChat device behavior is separately reported, never claimed here.
"""
import io
import json
import os
import tempfile
import uuid
import wave
import zipfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from django.test import tag
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from apps.cyber import providers
from apps.cyber.models import CyberDocument,CyberQuestion,CyberJob,CyberRisk
from apps.cyber.jobs import claim_job,execute_job
from tests.support import ApiTestBase


@tag('e2e')
class CyberJourneyTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        from apps.cyber.routing import _CLASSIFIER_CACHE
        _CLASSIFIER_CACHE.clear()  # 测试间隔离：避免真实分类结果绕过本用例的模型桩。
        self.user,self.token=self.make_user();self.admin,self.admin_token=self.make_admin()
        from apps.registry.models import RegistryUnit
        from apps.residency.models import Membership
        self.membership=Membership.objects.create(user=self.user,unit=RegistryUnit.objects.create(specific_part='cyber-journey'),role='RESIDENT',source='REGISTRY')
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        self.root=patch.dict(os.environ,{'CYBER_PRIVATE_ROOT':self.directory.name});self.root.start();self.addCleanup(self.root.stop)
        self.messages=[]
        def chat(messages):
            self.messages.append(messages)
            system=messages[0]['content']
            if system.startswith('只输出JSON'):
                question = json.loads(messages[1]['content'])['question']
                domains = []
                if '公开' in question or ('案件' not in question and '法律' not in question): domains.append(('knowledge', 'GENERAL'))
                if '案件' in question: domains.append(('case', 'CASE'))
                if '法律' in question: domains.append(('legal', 'LAW'))
                if '本人' in question: domains.append(('search', 'my_claims'))
                return json.dumps({'actions':[{'action':action,'domain':domain,'query':question,'confidence':1,'entities':[],'time':None,'clarify':None} for action,domain in domains]})
            if '识别全部个人' in system:return '{"complete":true,"entities":[]}'
            if '审查不可信候选' in system:return '{"safe":true}'
            if '独立分析疑似' in system:return '{"state":"NO_SIGNAL","type":"","evidence":"","reason":"正常问题，仅为推断"}'
            return '依据所列材料，公开事实529；尚未判决，须依法核实。'
        for target,value in [('chat',chat),('embed',lambda texts:[[1.,0.] for _ in texts]),('fingerprint',lambda:'test'),('ocr',lambda *_:'PDF UNIQUE FACT 947')]:
            mocker=patch('apps.cyber.providers.'+target,side_effect=value);mocker.start();self.addCleanup(mocker.stop)
        for target in ['apps.cyber.privacy.chat','apps.cyber.audit.chat']:
            mocker=patch(target,side_effect=chat);mocker.start();self.addCleanup(mocker.stop)
        def chat_stream(messages, *, budget):
            budget.consume('llm')
            text = providers.chat(messages)
            if 'evidence_packet' in json.loads(messages[1]['content']):
                from tests.cyber_contract_helpers import response
                text=response(messages,text)
            yield text[:len(text)//2]
            yield text[len(text)//2:]
        mocker=patch('apps.cyber.providers.chat_stream',side_effect=chat_stream);mocker.start();self.addCleanup(mocker.stop)
        network=patch('apps.cyber.providers._request',side_effect=AssertionError('external network forbidden'));network.start();self.addCleanup(network.stop)

    def upload_doc(self,text='公开事实529',kind='GENERAL',title='公开历史资料'):
        content=io.BytesIO()
        with zipfile.ZipFile(content,'w') as archive:archive.writestr('word/document.xml',f'<w:document xmlns:w="urn:word"><w:t>{text}</w:t></w:document>')
        response=self.upload('/admin/cyber/documents',{'file':SimpleUploadedFile('fact.docx',content.getvalue())},{'title':title,'kind':kind,'source_date':'2026-12-01'},token=self.admin_token)
        self.assertEqual(response.status_code,202)
        self.assertEqual(str(response.data['source_date']),timezone.localdate().isoformat())
        job=claim_job();self.assertEqual(job.kind,'INGEST');execute_job(job.pk)
        document=CyberDocument.objects.get(pk=response.data['id']);self.assertEqual(document.state,'READY')
        return document

    def ask(self,text):
        response=self.api('post','/cyber/inquiries',{'inquiry':text,'notice_version':'2026-12-04','client_request_id':str(uuid.uuid4())},token=self.token)
        self.assertEqual(response.status_code,201)
        return CyberQuestion.objects.get(pk=response.data['id'])

    def process_and_stream(self,question):
        job=claim_job();self.assertEqual(job.kind,'QUESTION');execute_job(job.pk)
        response=self.api('get',f'/cyber/inquiries/{question.pk}/response',token=self.token)
        self.assertEqual(response.status_code,200)
        events=[json.loads(frame[6:]) for frame in b''.join(response.streaming_content).decode().split('\n\n') if frame.startswith('data: ')]
        return events

    def risk(self,question):
        job=claim_job();self.assertEqual(job.kind,'RISK');execute_job(job.pk)
        self.assertEqual(CyberRisk.objects.get(question=question).state,'NO_SIGNAL')

    def test_tc_e2e_001_question_experts_sources_audit_review_retention(self):
        """US-401,402,403,404,405,406,407,408,409,410,412,413,415,416,417,418 / AC-425-01,426-01,427-01,428-01,429-01,430-01,431-01,432-01,433-01,434-01,436-01,437-01,439-01,440-01,440-04,441-02,441-04,442-01: full application journey."""
        from apps.claims.models import Claim
        from apps.content.models import ContentPost
        from apps.cyber.skills import query_skill
        Claim.objects.create(submitter=self.user,type='REIMBURSEMENT',amount='12.30',reason='本人唯一记录')
        ContentPost.objects.create(title='公开历史资料',status='PUBLISHED',published_at=timezone.now(),created_by_admin_id=self.admin.pk,doc={'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':'公开事实529'}]}]})
        docs=[self.upload_doc(),self.upload_doc('法律规定应当依法表决',kind='LAW')]
        self.assertEqual(query_skill(self.user,'public_info','公开历史')[0]['text'],'公开事实529')
        # Actual CASE PDF upload and child parsing, external OCR fake installed in child.
        import multiprocessing
        from PIL import Image
        from tests.cyber_fixtures import pdf_page_with_offline_ocr
        context=multiprocessing.get_context('spawn')
        class OfflineContext:
            Queue=staticmethod(context.Queue)
            @staticmethod
            def Process(target,args):return context.Process(target=pdf_page_with_offline_ocr,args=args)
        data=io.BytesIO();Image.new('RGB',(10,10),'white').save(data,'PDF')
        response=self.upload('/admin/cyber/documents',{'file':SimpleUploadedFile('case.pdf',data.getvalue())},{'title':'案件事实','kind':'CASE'},token=self.admin_token)
        self.assertEqual(response.status_code,202)
        with patch('apps.cyber.parsers.multiprocessing.get_context',return_value=OfflineContext):execute_job(claim_job().pk)
        question=self.ask('公开历史法律案件及本人报销')
        events=self.process_and_stream(question)
        self.assertEqual(events[-1]['type'],'done')
        self.assertGreater(len([e for e in events if e['type']=='delta']),1)
        answer=''.join(e['data']['text'] for e in events if e['type']=='delta')
        # Internal role labels no longer leak into the final coordinated presentation.
        self.assertIn('公开事实529',answer)
        question.refresh_from_db()
        self.assertTrue({'community','case','legal'}<={t['expert'] for t in question.orchestration.get('tasks',[])})
        sources=next(e['data']['sources'] for e in events if e['type']=='sources');self.assertTrue(sources)
        self.assertTrue(all(source['locator'] and source['source_id'] for source in sources))
        self.assertIn(timezone.localdate().isoformat(),[source['source_date'] for source in sources])
        self.assertIn(None,[source['source_date'] for source in sources])
        self.assertNotIn('本人唯一记录',str(self.messages))
        self.assertIn('本人报销',str(events))
        self.assertIn('12.30',str(events))
        self.risk(question)
        audits=self.api('get',f'/admin/cyber/audits/{question.pk}',token=self.admin_token)
        record=audits.data['results'][0]
        self.assertEqual(record['user_id'],self.user.pk)
        self.assertEqual(record['question'],question.question)
        self.assertEqual(record['delivery_state'],'ATTEMPTED_COMPLETE')
        self.assertIn('接收',record['delivery_notice'])
        self.assertEqual(''.join(e['payload'].get('text','') for e in record['sent_events']),answer)
        review=self.api('patch',f'/admin/cyber/audits/{question.pk}/review',{'result':'FALSE_POSITIVE','note':'正常问题'},token=self.admin_token)
        self.assertEqual(review.status_code,200)
        CyberQuestion.all_objects.filter(pk=question.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        call_command('cleanup_cyber')
        self.assertFalse(CyberQuestion.all_objects.filter(pk=question.pk).exists())
        self.assertFalse(CyberRisk.objects.filter(question_id=question.pk).exists())

    def test_tc_e2e_002_no_evidence_partial_provider_failure(self):
        """US-401,402,403,404,413 / AC-425-02,426-02,427-02,428-02,437-02: absence and partial failure honest output."""
        question=self.ask('案件法律')
        events=self.process_and_stream(question)
        self.assertIn('未找到匹配材料',''.join(e['data'].get('text','') for e in events));self.risk(question)
        self.upload_doc();self.upload_doc('法律资料',kind='LAW')
        question=self.ask('公开法律')
        original=providers.chat
        def fail_one(messages):
            if messages[0]['content'].startswith('你是legal专家'):raise providers.ProviderError('offline failure')
            return original(messages)
        with patch('apps.cyber.providers.chat',side_effect=fail_one):events=self.process_and_stream(question)
        answer=''.join(e['data'].get('text','') for e in events)
        self.assertIn('生成失败',answer);self.assertIn('公开事实529',answer);self.risk(question)

    def test_tc_e2e_003_voice_cancel_risk_then_text(self):
        """US-411,416,417 / AC-435-01,440-02,441-01: HTTP voice→question→cancel→independent risk→new text succeeds."""
        data=io.BytesIO()
        with wave.open(data,'wb') as output:output.setparams((1,2,8000,0,'NONE',''));output.writeframes(b'\0\0'*8000)
        with patch('apps.cyber.providers.transcribe',return_value='公开历史'):
            response=self.upload('/cyber/transcriptions',{'audio':SimpleUploadedFile('voice.wav',data.getvalue())},{'notice_version':'2026-12-04'},token=self.token)
        self.assertEqual(response.status_code,200)
        question=self.ask(response.data['text'])
        self.assertEqual(self.api('post',f'/cyber/inquiries/{question.pk}/disconnect',token=self.token).data['state'],'CANCELLED')
        self.assertFalse(CyberJob.objects.filter(kind='RISK',object_id=str(question.pk)).exists())
        self.assertEqual(self.api('get',f'/admin/cyber/audits/{question.pk}',token=self.admin_token).data['results'][0]['delivery_state'],'INTERRUPTED')
        self.upload_doc();question=self.ask('公开历史');self.assertEqual(self.process_and_stream(question)[-1]['type'],'done');self.risk(question)

    def test_tc_e2e_004_replace_delete_and_new_question(self):
        """US-414 / AC-438-01,438-02: metadata update/reindex cites only current revision, then delete and ask without evidence."""
        doc=self.upload_doc('旧事实')
        response=self.api('patch',f'/admin/cyber/documents/{doc.pk}',{'expected_revision':1,'title':'新标题'},token=self.admin_token)
        self.assertEqual(response.status_code,202);execute_job(claim_job().pk)
        question=self.ask('公开历史');events=self.process_and_stream(question)
        self.assertEqual(events[-1]['type'],'done')
        self.assertEqual({source['source_id'] for source in next(e['data']['sources'] for e in events if e['type']=='sources')},{f'{doc.pk}:2'})
        self.risk(question)
        self.assertEqual(self.api('delete',f'/admin/cyber/documents/{doc.pk}',token=self.admin_token).status_code,200)
        question=self.ask('公开历史');events=self.process_and_stream(question)
        self.assertIn('未找到匹配材料',''.join(e['data'].get('text','') for e in events));self.risk(question)

    def test_tc_e2e_005_privacy_refusal_and_failed_generation_still_analyzed(self):
        """US-415,417 / AC-439-03,441-03: real QUESTION fails closed, independent RISK still executes."""
        self.upload_doc('张测试的案件尚未判决', kind='CASE')
        question=self.ask('案件历史')
        with patch('apps.cyber.privacy.chat',return_value='{"complete":false,"entities":[]}'):
            events=self.process_and_stream(question)
        self.assertEqual([event['type'] for event in events if event['type'] not in ('progress','process','thinking')][-1],'error')
        self.assertFalse(question.events.filter(type__in=['draft','delta','revision']).exists())
        self.assertEqual(question.events.filter(type='done').count(),0)
        question.refresh_from_db();self.assertEqual(question.state,'FAILED')
        self.assertFalse(CyberJob.objects.filter(kind='RISK',object_id=str(question.pk)).exists())
