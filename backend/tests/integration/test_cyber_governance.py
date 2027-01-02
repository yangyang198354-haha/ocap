from pathlib import Path
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.cyber import jobs, rag
from apps.cyber.kb_slicing import pieces, sections
from apps.cyber.models import CyberDocument, CyberJob
from tests.integration import test_cyber_knowledge_workspace as workspace
from tests.support import ApiTestBase


class GovernanceTests(ApiTestBase):
    create = workspace.WorkspaceTests.create
    call = workspace.WorkspaceTests.call
    bulk = workspace.WorkspaceTests.bulk

    def setUp(self):
        super().setUp()
        import os
        import tempfile
        from unittest.mock import patch
        from apps.cyber import providers
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        for ctx in (patch.dict(os.environ, CYBER_PRIVATE_ROOT=root.name),
                    patch.object(providers, 'embed', side_effect=lambda items: [[1., 0.] for _ in items]),
                    patch.object(providers, 'fingerprint', return_value='test')):
            ctx.start()
            self.addCleanup(ctx.stop)
        rag.clear_corpus_cache()
        self.addCleanup(rag.clear_corpus_cache)
        self.admin, self.token = self.make_admin()
        self.user, self.other = self.make_user()
        self.doc = self.create()
        self.base = f'documents/{self.doc.pk}/'

    def mutate(self, action, status=200, **kwargs):
        response = self.call(self.base+'governance', {'expected_version':self.doc.version,
                             'action':action, **kwargs}, status)
        self.doc.refresh_from_db()
        return response.data

    def update(self, status=200, **kwargs):
        response = self.client_for(self.token).patch('/api/v1/admin/cyber/'+self.base[:-1],
            dict(expected_revision=self.doc.revision, expected_version=self.doc.version, **kwargs), format='multipart')
        self.assertEqual(response.status_code, status, response.data)
        self.doc.refresh_from_db()

    def ingest(self):
        jobs.ingest(self.doc.pk, self.doc.revision)
        CyberJob.objects.filter(kind='INGEST', object_id=str(self.doc.pk)).update(state='COMPLETE')
        self.doc.refresh_from_db()

    def test_links_scoped_folders_and_shared_cache(self):
        folder = self.call('folders', dict(scope='CASE', name='案例'), 201).data['id']
        original = self.doc.chunks.get().pk
        self.mutate('links', 400, locations={})
        self.mutate('links', 409, locations={'GENERAL':None}, expected_version=999)
        self.mutate('links', locations={'GENERAL':None,'CASE':folder})
        self.assertEqual(self.call(f'documents?kind=CASE&folder_id={folder}').data['count'], 1)
        self.assertEqual(self.call('documents?kind=CASE&folder_id=root').data['count'], 0)
        self.assertEqual(self.call('documents').data['count'], 1)
        self.assertEqual(self.call('knowledge/overview').data['unique'], 1)
        for kind in ('CASE','GENERAL','ALL'):
            hits = self.call('knowledge/retrieve', dict(kind=kind,q='停车规则')).data['results']
            self.assertEqual(len(hits), 1)
        self.assertEqual(self.doc.chunks.get().pk, original)
        self.assertEqual(CyberDocument.objects.count(), 1)
        self.mutate('links', locations={'CASE':folder})
        self.assertEqual(self.doc.kind, 'CASE')
        self.assertEqual(rag.search('停车规则', kind='GENERAL'), [])
        self.assertTrue(self.call(self.base+'governance?logs=1').data['results'])

    def test_permissions_and_expiry(self):
        for path in (self.base+'history', self.base+'governance', 'knowledge/inspect'):
            self.assertIn(self.api('get',workspace.ROOT+path,token=self.other).status_code,(401,403))
        today = timezone.localdate()
        self.update(400, valid_from='2028-03-05',valid_until='2028-01-01')
        self.update(valid_from=str(today), valid_until=str(today))
        self.assertTrue(rag.search('停车规则', kind='GENERAL'))
        self.update(valid_from='', valid_until=str(today-timedelta(days=1)))
        self.assertFalse(rag.search('停车规则', kind='GENERAL'))
        self.assertEqual(self.call('documents?state=EXPIRED').data['count'],1)
        self.assertEqual(self.call('knowledge/overview').data['groups'][0]['ready'],0)

    def test_preview_publish_rollback_and_purge(self):
        old_path = Path(self.doc.private_path)
        text = '第一章 通则\n第一条 业主停车规则。\n（一）通行。\n（二）登记。\n第二条 禁止占用通道。'
        self.update(202,file=SimpleUploadedFile('new.txt',text.encode()),edition='4.0')
        self.ingest()
        new_path = Path(self.doc.private_path)
        self.assertTrue(old_path.exists())
        self.assertEqual(self.call(self.base+'history').data['results'][0]['edition'],'V3.2')
        old = self.call(self.base+'governance?revision=1').data
        self.assertIn('停车',old['sections'][0]['text'])
        params = dict(mode='article')
        result = self.mutate('preview',**params)
        self.assertEqual(len(result['chunks']),2)
        params.update(cut=[result['sections'][0]['id']],skip=[result['sections'][1]['id']])
        self.mutate('slicing',409,token=result['token'],**params)
        result = self.mutate('preview',**params)
        self.assertEqual(len(result['chunks']),3)
        self.mutate('slicing',202,token=result['token'],**params)
        self.ingest()
        self.assertEqual(list(self.doc.chunks.order_by('chunk_no').values_list('text',flat=True)),
                         [c['text'] for c in result['chunks']])
        self.assertEqual(len(self.mutate('preview',mode='chapter')['chunks']),1)
        self.call(self.base+'history',dict(revision=1,expected_version=1),409)
        self.call(self.base+'history',dict(revision=1,expected_version=self.doc.version),202)
        self.doc.refresh_from_db()
        self.ingest()
        self.assertEqual(self.doc.edition,'V3.2')
        self.assertEqual(self.doc.revision,4)
        self.assertEqual(self.doc.slicing,{})
        self.bulk('trash')
        with self.captureOnCommitCallbacks(execute=True):
            self.bulk('purge',confirm='PURGE')
        self.assertFalse(old_path.exists() or new_path.exists() or self.doc.sources.exists() or self.doc.originals.exists())

    def test_exact_duplicate_review(self):
        self.bulk('copy', kind='LAW', folder_id=None)
        rows = self.call('knowledge/inspect').data['results']
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['checksum'], rows[1]['checksum'])
        self.mutate('reviewed',409,checksum='stale')
        self.mutate('reviewed',checksum=rows[0]['checksum'])
        self.assertTrue(self.call('knowledge/inspect').data['results'][0]['reviewed'])

    def test_docx_runs_are_not_paragraphs_in_legacy_preview(self):
        from tests.integration.test_cyber_kb_files import docx_file
        from apps.cyber.parsers import extract
        from apps.cyber.kb_slicing import source_pages

        xml = ('</w:t><w:p><w:r><w:t>第一</w:t></w:r><w:r><w:t>条 正文</w:t></w:r></w:p>'
               '<w:p><w:r><w:t>（一）登记。</w:t></w:r></w:p><w:t>')
        self.update(202, file=docx_file(text=xml))
        body = '第一条 正文\n（一）登记。'
        self.assertEqual(extract(self.doc.private_path)[0][1], body)
        self.ingest()
        self.doc.sources.all().delete()
        self.doc.chunks.update(locator='body', text='第一\n条 正文\n（一）登记。')
        pages = source_pages(self.doc, self.doc.revision)
        self.assertEqual(pages[0][1], body)
        self.assertEqual(len(pieces(sections(pages), {'mode': 'paragraph'})), 2)

    def test_chapter_boundaries_and_long_articles(self):
        items = sections([('body','第一章 通则\n第一条 事项。\n第二条 权利。\n第二章 其他\n第三条 义务。')])
        self.assertEqual(len(pieces(items,{'mode':'chapter'})),2)
        parts = pieces(sections([('body','第一条 '+('长'*1500))]),{})
        self.assertEqual(parts[0]['text'][-100:],parts[1]['text'].removeprefix('第一条 ')[:100])
        self.assertTrue(all(len(i['text']) <= 800 for i in parts))
        rows = sections([('body', '第一章 通行\n第一条 登记。\n（一）步行。\n（二）车辆。')])
        paragraphs = pieces(rows, {'mode': 'paragraph'})
        self.assertEqual(len(paragraphs), 3)
        self.assertTrue(all(p['text'].startswith('第一章 通行\n第一条') for p in paragraphs))
