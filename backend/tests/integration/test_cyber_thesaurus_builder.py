"""MOD-441: build_thesaurus scans RAG LAW + 信息公开 OCR and writes the artifact."""
import json
import os
import tempfile
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, tag
from django.utils import timezone

from apps.content.models import ContentPost, ContentPostSearch
from apps.cyber import thesaurus
from apps.cyber.models import CyberChunk, CyberDocument


@tag('integration')
class BuildThesaurusCommandTests(TestCase):
    def setUp(self):
        thesaurus.reset()
        self.addCleanup(thesaurus.reset)
        self._dir = tempfile.mkdtemp()
        self.path = os.path.join(self._dir, 'thesaurus.json')

    def _seed_law_doc(self):
        doc = CyberDocument.objects.create(
            title='民法典（物权编）', kind='LAW', active=True, state='READY', revision=1)
        CyberChunk.objects.create(
            document=doc, revision=1, chunk_no=0,
            text='第九百四十六条\n物业服务合同终止后，原物业服务人应当退出物业服务区域，'
                 '并向业主委员会移交相关资料。退场、交接应依法进行。',
            locator='p1', embedding=b'', dimension=0, model_fingerprint='seed')
        return doc

    def _seed_ocr_post(self):
        post = ContentPost.objects.create(
            title='关于物业退场的公告', status='PUBLISHED', published_at=timezone.now(),
            created_by_admin_id=1, doc={})
        ContentPostSearch.objects.create(
            post=post, body_text='', ocr_state='COMPLETE',
            ocr_text='依据《物业管理条例》第六十九条退场交接。另见《广西壮族自治区物业管理条例》相关规定。')
        return post

    def test_builds_artifact_from_rag_and_ocr_without_provider_calls(self):
        self._seed_law_doc()
        post = self._seed_ocr_post()
        with patch.dict(os.environ, {'CYBER_THESAURUS_PATH': self.path}), \
                patch('apps.cyber.providers.chat', side_effect=AssertionError('chat must not be called')), \
                patch('apps.cyber.providers.embed', side_effect=AssertionError('embed must not be called')):
            thesaurus.reset()
            call_command('build_thesaurus', limit=100)

        self.assertTrue(os.path.exists(self.path))
        with open(self.path, encoding='utf-8') as fh:
            artifact = json.load(fh)
        self.assertEqual(artifact['version'], thesaurus.ARTIFACT_VERSION)
        keywords = [e['keyword'] for e in artifact['entries']]
        self.assertIn('民法典（物权编）', keywords)
        self.assertIn('广西壮族自治区物业管理条例', keywords)
        self.assertIn('退场', keywords)
        tagged_ids = {p['post_id'] for p in artifact['ocr_law_posts']}
        self.assertIn(post.pk, tagged_ids)
        tagged = next(p for p in artifact['ocr_law_posts'] if p['post_id'] == post.pk)
        self.assertIn('物业管理条例', tagged['matched_laws'])
        self.assertIn('第六十九条', tagged['articles'])
        self.assertGreaterEqual(artifact['stats']['rag_law_docs'], 1)
        self.assertGreaterEqual(artifact['stats']['ocr_law_tagged'], 1)

    def test_generated_artifact_is_loaded_by_thesaurus(self):
        self._seed_law_doc()
        self._seed_ocr_post()
        with patch.dict(os.environ, {'CYBER_THESAURUS_PATH': self.path}):
            thesaurus.reset()
            call_command('build_thesaurus', limit=100)
            thesaurus.reset()
            keywords = [e.keyword for e in thesaurus.load()]
        self.assertIn('广西壮族自治区物业管理条例', keywords)

    def test_dry_run_does_not_write_file(self):
        self._seed_law_doc()
        with patch.dict(os.environ, {'CYBER_THESAURUS_PATH': self.path}):
            thesaurus.reset()
            call_command('build_thesaurus', limit=100, dry_run=True)
        self.assertFalse(os.path.exists(self.path))

    def test_report_flag_writes_csv(self):
        self._seed_law_doc()
        csv_path = os.path.join(self._dir, 'thesaurus.csv')
        with patch.dict(os.environ, {'CYBER_THESAURUS_PATH': csv_path.replace('.csv', '.json')}):
            thesaurus.reset()
            call_command('build_thesaurus', limit=100, report=True)
        self.assertTrue(os.path.exists(csv_path))
