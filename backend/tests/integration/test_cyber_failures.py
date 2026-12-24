"""AC-436/438/440 worker and storage failures; real application modules."""
import io
import os
import tempfile
import uuid
import zipfile
from datetime import date
from pathlib import Path
from unittest.mock import patch
from django.test import tag
from django.db import DatabaseError
from django.utils import timezone
from apps.cyber.models import CyberDocument, CyberEvent, CyberJob, CyberQuestion
from apps.cyber.jobs import ingest
from apps.cyber.rag import search
from tests.support import ApiTestBase
from tests.integration import test_cyber_boundaries as boundaries


@tag('integration')
class CyberFailureTests(ApiTestBase):
    question = boundaries.CyberBoundaryTests.question
    chunk = boundaries.CyberBoundaryTests.chunk

    def setUp(self):
        super().setUp()
        self.user, self.token = self.make_user()
        from apps.registry.models import RegistryUnit
        from apps.residency.models import Membership
        unit=RegistryUnit.objects.create(specific_part='cyber-failures-unit')
        self.membership=Membership.objects.create(user=self.user,unit=unit,role='OWNER',source='REGISTRY')
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    @patch('apps.cyber.providers.embed', side_effect=lambda texts: [[1.,0.] for _ in texts])
    @patch('apps.cyber.providers.ocr', return_value='PNG UNIQUE FACT 731')
    def test_tc_int_013_real_docx_png_ingest(self, *_):
        """US-405,412 / AC-429-01,436-01: real files parse and index without mocking ingestion."""
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docx = root/'sample.docx'
            with zipfile.ZipFile(docx,'w') as archive:
                archive.writestr('word/document.xml', '<w:document xmlns:w="urn:word"><w:t>DOCX UNIQUE FACT 529</w:t></w:document>')
            image = root/'sample.png'; Image.new('RGB',(2,2),'white').save(image)
            for file, fact in [(docx,'DOCX UNIQUE FACT 529'),(image,'PNG UNIQUE FACT 731')]:
                row=CyberDocument.objects.create(title=file.name,kind='GENERAL',private_path=str(file))
                ingest(row.pk,1); row.refresh_from_db()
                self.assertEqual(row.state,'READY')
                self.assertIn(fact,[hit.text for hit in search(fact)])

    def test_tc_int_015_audit_write_failure_no_delta(self):
        """US-416 / AC-440-02: audit delivery write failure must precede any delta."""
        question=self.question(); question.state='COMPLETE'; question.save()
        CyberEvent.objects.create(question=question,seq=1,type='delta',payload={'text':'SECRET CANDIDATE'})
        response=self.api('get',f'/cyber/inquiries/{question.pk}/response',token=self.token)
        with patch.object(CyberEvent,'save',side_effect=DatabaseError('injected write failure')):
            data=b''.join(response.streaming_content)
        self.assertIn(b'STREAM_FAILED',data)
        self.assertNotIn(b'SECRET CANDIDATE',data)

    @patch('apps.cyber.providers.fingerprint', return_value='test')
    @patch('apps.cyber.providers.embed', side_effect=lambda texts: [[1.,0.] for _ in texts])
    def test_tc_int_018_real_pdf_spawn_ingest(self, *_):
        """US-403,405,412 / AC-427-01,429-01,436-01: actual PDFium child parsing and semantic recall."""
        import multiprocessing
        from PIL import Image
        from tests.cyber_fixtures import pdf_page_with_offline_ocr
        context=multiprocessing.get_context('spawn')
        class OfflineContext:
            Queue=staticmethod(context.Queue)
            @staticmethod
            def Process(target,args):
                # The OS process boundary installs only an external OCR provider fake.
                return context.Process(target=pdf_page_with_offline_ocr,args=args)
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'case.pdf'; Image.new('RGB',(10,10),'white').save(file,'PDF')
            row=CyberDocument.objects.create(title='case',kind='CASE',private_path=str(file))
            with patch('apps.cyber.parsers.multiprocessing.get_context',return_value=OfflineContext):
                ingest(row.pk,1)
            row.refresh_from_db(); self.assertEqual(row.state,'READY')
            self.assertEqual(search('PDF UNIQUE FACT 947',kind='CASE')[0].text,'PDF UNIQUE FACT 947')

    @patch('apps.cyber.providers.fingerprint', return_value='test')
    @patch('apps.cyber.providers.embed', side_effect=lambda texts: [[1.,0.] for _ in texts])
    def test_tc_int_014_admin_crud_cas_and_replace(self,*_):
        """US-412,414 / AC-436-03,438-01,438-02: actual upload, version CAS, replacement and deletion."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        def upload(text):
            data=io.BytesIO()
            with zipfile.ZipFile(data,'w') as archive:
                archive.writestr('word/document.xml',f'<w:document xmlns:w="urn:word"><w:t>{text}</w:t></w:document>')
            return SimpleUploadedFile('fact.docx',data.getvalue())
        admin,token=self.make_admin()
        path='/admin/cyber/documents'
        with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,{'CYBER_PRIVATE_ROOT':directory}):
            denied=self.upload(path,{'file':upload('OLD')},{'title':'fact','kind':'GENERAL'},token=self.token)
            self.assertEqual(denied.status_code,403)
            created=self.upload(path,{'file':upload('OLD')},{'title':'fact','kind':'GENERAL','source_date':'2000-01-01'},token=token)
            self.assertEqual(created.status_code,202)
            self.assertEqual(str(created.data['source_date']),timezone.localdate().isoformat())
            doc=CyberDocument.objects.get(pk=created.data['id']); ingest(doc.pk,1)
            self.assertEqual(search('OLD')[0].text,'OLD')
            target=path+f'/{doc.pk}'
            self.assertEqual(self.api('patch',target,{'expected_revision':999,'title':'bad'},token=token).status_code,409)
            doc.source_date=date(2020,1,1); doc.save(update_fields=['source_date'])
            response=self.client_for(token).patch('/api/v1'+target,{'expected_revision':1,'file':upload('NEW')},format='multipart')
            self.assertEqual(response.status_code,202)
            self.assertEqual(str(response.data['source_date']),timezone.localdate().isoformat())
            self.assertEqual(search('OLD'),[])
            ingest(doc.pk,2)
            self.assertEqual([hit.text for hit in search('NEW')],['NEW'])
            doc.refresh_from_db(); doc.source_date=date(2020,1,1); doc.save(update_fields=['source_date'])
            meta=self.api('patch',target,{'expected_revision':2,'title':'fact'},token=token)
            self.assertEqual(meta.status_code,202)
            self.assertEqual(str(meta.data['source_date']),'2020-01-01')
            self.assertEqual(self.api('delete',target,token=token).status_code,200)
            self.assertEqual(search('NEW'),[])

    def test_tc_int_019_cleanup_safe_root(self):
        """US-414 / AC-438-01,02: deferred cleanup cannot delete a path outside private root."""
        from django.core.management import call_command
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'private';root.mkdir()
            outside=Path(directory)/'keep.txt';outside.write_text('keep')
            doc=CyberDocument.objects.create(title='pending',kind='GENERAL',state='DELETE_PENDING',private_path=str(outside))
            with patch.dict(os.environ,{'CYBER_PRIVATE_ROOT':str(root)}):call_command('cleanup_cyber')
            self.assertTrue(outside.exists());doc.refresh_from_db()
            self.assertEqual(doc.state,'DELETE_PENDING')

    def test_tc_int_016_merge_preserves_audit_and_collision(self):
        """US-416,417 / AC-440-01,04,441-04: merge preserves sessions and retention despite collision."""
        from apps.cyber.apps import merge_questions
        from apps.cyber.models import CyberRisk
        primary=self.question(); other,_=self.make_user()
        secondary=CyberQuestion.objects.create(user=other,question='second',notice_version='2026-12-04',client_request_id=primary.client_request_id)
        deadline=secondary.expires_at; request_id=secondary.client_request_id
        event=CyberEvent.objects.create(question=secondary,seq=1,type='delta',payload={'text':'fact'})
        risk=CyberRisk.objects.create(question=secondary,state='NO_SIGNAL')
        merge_questions(self.user.pk,other.pk); secondary.refresh_from_db()
        self.assertEqual(secondary.user_id,self.user.pk)
        self.assertEqual(secondary.expires_at,deadline)
        self.assertNotEqual(secondary.client_request_id,request_id)
        self.assertTrue(CyberEvent.objects.filter(pk=event.pk,question=secondary).exists())
        self.assertTrue(CyberRisk.objects.filter(pk=risk.pk,question=secondary).exists())
