import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from apps.cyber import jobs, providers, rag
from apps.cyber.models import CyberDocument, CyberJob
from tests.integration.test_cyber_kb_files import docx_file
from tests.support import ApiTestBase

ROOT = '/admin/cyber/'
KB = ROOT + 'knowledge/'


class WorkspaceTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.admin, self.token = self.make_admin()
        self.user, self.other = self.make_user()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for ctx in (patch.dict(os.environ, CYBER_PRIVATE_ROOT=folder.name),
                    patch.object(providers, 'embed', side_effect=lambda parts: [[1., 0.] for _ in parts]),
                    patch.object(providers, 'fingerprint', return_value='test')):
            ctx.start()
            self.addCleanup(ctx.stop)
        rag.clear_corpus_cache()
        self.addCleanup(rag.clear_corpus_cache)
        self.doc = self.create()

    def create(self, name='管理规约', folder=None, queued=False):
        data = dict(title=name, kind='GENERAL', edition='V3.2', note='示例')
        if folder:
            data['folder_id'] = str(folder)
        response = self.upload(ROOT+'documents', {'file': docx_file(text='管理规约 业主停车规则')},
                               data, token=self.token)
        self.assertEqual(response.status_code, 202, response.content)
        row = CyberDocument.objects.get(pk=response.data['id'])
        if not queued:
            jobs.ingest(row.pk, row.revision)
            CyberJob.objects.filter(kind='INGEST', object_id=str(row.pk)).update(state='COMPLETE')
            row.refresh_from_db()
        return row

    def call(self, url, data=None, status=200):
        response = self.api('post' if data is not None else 'get', ROOT+url, data, token=self.token)
        self.assertEqual(response.status_code, status, getattr(response,'data',None))
        return response

    def bulk(self, action, rows=None, status=200, **kwargs):
        rows = rows or [self.doc]
        data = dict(action=action, items=[dict(id=d.pk,version=d.version) for d in rows], **kwargs)
        r = self.call('knowledge/bulk', data, status)
        for d in rows:
            d.refresh_from_db()
        return r.data

    def test_failed_copy_cleans_files_and_leaves_sources_intact(self):
        pending = self.create('pending', queued=True)
        root = Path(self.doc.private_path).parent
        originals = set(root.iterdir())
        self.bulk('copy', [self.doc, pending], 409, kind='LAW', folder_id=None)
        self.assertEqual(set(root.iterdir()), originals)
        self.assertEqual(CyberDocument.objects.count(), 2)
        self.assertEqual(self.doc.chunks.count(), 1)

    def test_paused_document_stays_paused_after_recovery_in_another_library(self):
        self.bulk('pause')
        self.bulk('trash')
        self.bulk('restore', kind='CASE', folder_id=None)
        self.assertEqual(self.doc.kind, 'CASE')
        self.assertFalse(self.doc.active)
        self.assertEqual(self.call(f'documents/{self.doc.pk}').data['chunk_count'], 1)
        self.assertEqual(self.call('knowledge/tasks').data['results'][0]['chunk_count'], 1)

    def test_model_mismatch_and_oversized_keys(self):
        with patch.object(rag, 'search', side_effect=providers.ProviderError('INDEX_MODEL_MISMATCH')):
            self.call('knowledge/retrieve', dict(q='停车', kind='GENERAL'), 503)
        self.call('knowledge/bulk', dict(action='pause', items=[dict(id=2**64, version=1)]), 400)

    def test_utf8_text_ingestion_and_format_limits(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        def send(kind, raw):
            return self.upload(ROOT+'documents', {'file': SimpleUploadedFile('note.txt', raw)},
                               dict(title='说明', kind=kind), token=self.token)
        content = 'PK 停车管理办法'.encode('utf-8-sig')
        for kind, raw in [('CASE', content), ('LAW', bytes([255])), ('GENERAL', bytes([0]))]:
            self.assertEqual(send(kind, raw).status_code, 400)
        response = send('GENERAL', content)
        self.assertEqual(response.status_code, 202)
        key = response.data['id']
        jobs.ingest(key, 1)
        self.assertEqual(self.call(f'documents/{key}/text/content').data['text'], 'PK 停车管理办法')
        self.assertEqual(CyberDocument.objects.get(pk=key).chunks.get().text, 'PK 停车管理办法')
        self.assertEqual(b''.join(self.call(f'documents/{key}/original/content').streaming_content), content)

    def test_legacy_private_roots_only(self):
        from apps.cyber.kb_admin import file_path
        from apps.core.errors import ApiError
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve() / 'backend'
            with self.settings(BASE_DIR=base):
                for root in (base / 'var/cyber-private', base.parent / 'cyber/private'):
                    self.doc.private_path = str(root / 'old.pdf')
                    self.assertEqual(file_path(self.doc), root / 'old.pdf')
                self.doc.private_path = str(base.parent / 'cyber/other/secret.pdf')
                with self.assertRaises(ApiError):
                    file_path(self.doc)

    def test_permissions(self):
        for path in ('knowledge/tasks','knowledge/overview',f'documents/{self.doc.pk}/chunks/content',
                     f'documents/{self.doc.pk}/original/content','knowledge/retrieve','knowledge/bulk'):
            method = 'post' if path.endswith(('retrieve','bulk')) else 'get'
            self.assertIn(self.api(method,ROOT+path,{},token=self.other).status_code,(401,403))

    def test_nested_search_and_kind_boundary(self):
        a = self.call('folders',dict(name='规约',scope='GENERAL'),201).data['id']
        b = self.call('folders',dict(name='档案',parent_id=a),201).data['id']
        child = self.create('归档',b)
        self.assertEqual(self.call(f'documents?folder_id={a}&deep=1&body=1&q=停车&kind=GENERAL&ext=docx').data['count'],1)
        self.assertEqual(self.call(f'documents?folder_id={a}').data['count'],0)
        self.bulk('move',[child],400,folder_id=b,kind='LAW')
        self.assertEqual(self.call('knowledge/overview').data['scopes'][b], 'GENERAL')
        self.bulk('move',[child],folder_id=None,kind='CASE')
        self.assertEqual(child.kind,'CASE')

    def test_scope_preview_retrieval_and_pause(self):
        row = self.doc
        key = row.pk
        self.create('另一个')
        result = self.call('knowledge/retrieve', dict(document_id=key,kind='GENERAL',q='管理规约')).data
        self.assertEqual([h['id'] for h in result['results']],[key])
        self.assertEqual(result['results'][0]['chunk_no'],0)
        self.call('knowledge/retrieve', dict(document_id=key,kind='CASE',q='停车'),400)
        self.assertIn('业主停车规则', self.call(f'documents/{key}/text/content').data['text'])
        data = self.call(f'documents/{key}/chunks/content').data
        self.assertNotIn('embedding',data['results'][0])
        self.call(f'documents/{key}/chunks/content?revision=2',status=409)
        res = self.call(f'documents/{key}/original/content')
        self.assertTrue(b''.join(res.streaming_content).startswith(b'PK'))
        self.bulk('pause')
        self.assertFalse(row.active)
        self.call('knowledge/retrieve',dict(kind='GENERAL',q='停车',document_id=key),400)
        self.bulk('retry')
        jobs.ingest(key,row.revision)
        row.refresh_from_db()
        self.assertFalse(row.active)
        self.bulk('resume')
        self.assertTrue(row.active)

    def test_atomic_conflict_restore_and_purge(self):
        row = self.doc
        path = Path(row.private_path)
        second = self.create('另一份')
        second.version += 1
        self.bulk('trash',[row,second],409)
        self.assertTrue(row.active)
        original = row.chunks.get().pk
        self.bulk('trash',[row,second])
        self.assertTrue(path.exists())
        self.assertEqual(self.call('documents').data['count'],0)
        self.assertEqual(self.call('documents?trash=1').data['count'],2)
        self.call(f'documents/{row.pk}/original/content',status=404)
        self.bulk('restore')
        self.assertTrue(row.active)
        self.assertEqual(row.chunks.get().pk,original)
        self.bulk('purge',status=409,confirm='PURGE')
        self.bulk('trash')
        self.bulk('purge',status=400)
        with self.captureOnCommitCallbacks(execute=True):
            self.bulk('purge',confirm='PURGE')
        self.assertFalse(path.exists())
        self.assertFalse(row.chunks.exists())
        self.assertTrue(Path(second.private_path).exists())

    def test_task_list_matches_numeric_document_id_and_current_revision(self):
        doc = self.doc
        current = CyberJob.objects.create(kind='INGEST', object_id=str(doc.pk), revision=doc.revision, state='FAILED')
        CyberJob.objects.create(kind='INGEST', object_id=str(doc.pk), revision=doc.revision + 1)
        CyberJob.objects.create(kind='QUESTION', object_id=str(doc.pk))
        data = self.call('knowledge/tasks?state=FAILED').data
        self.assertEqual([(r['id'], r['job_id']) for r in data['results']], [(doc.pk, current.pk)])

    def test_jobs_cancel_and_retry(self):
        queued = self.create('在途',queued=True)
        task = self.call('knowledge/tasks?state=QUEUED').data['results'][0]
        self.assertEqual(task['id'],queued.pk)
        self.bulk('cancel',[queued])
        jobs.ingest(queued.pk,1)
        queued.refresh_from_db()
        self.assertEqual(queued.state,'CANCELLED')
        self.bulk('retry',[queued])
        self.assertEqual(queued.revision,2)
        self.assertEqual(self.call('knowledge/tasks?state=QUEUED').data['count'],1)
        self.bulk('trash',[queued])
        self.bulk('restore',[queued])
        self.assertEqual(queued.state,'CANCELLED')

    def test_copy_preserves_original_and_edit_does_not_reindex(self):
        row=self.doc
        clone=CyberDocument.objects.get(pk=self.bulk('copy',kind='LAW',folder_id=None)['ids'][0])
        self.assertFalse(clone.active)
        self.assertNotEqual(clone.private_path,row.private_path)
        self.assertTrue(Path(clone.private_path).exists())
        self.assertEqual(clone.chunks.get().embedding,row.chunks.get().embedding)
        result=self.client_for(self.token).patch(f'/api/v1/admin/cyber/documents/{row.pk}',
            dict(title='新标题',expected_revision=1,expected_version=1,edition='3.3'),format='multipart')
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.data['revision'],1)
        self.assertTrue(result.data['active'])
        self.assertEqual(result.data['edition'],'3.3')
