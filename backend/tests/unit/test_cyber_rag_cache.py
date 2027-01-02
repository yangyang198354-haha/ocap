"""P0: 进程内 chunk 矩阵缓存的行为与失效边界。"""
import struct
from unittest.mock import patch

from django.test import TestCase

from apps.cyber import rag
from apps.cyber.models import CyberChunk, CyberDocument


class RagCorpusCacheTests(TestCase):
    def setUp(self):
        rag.clear_corpus_cache()
        self.document = CyberDocument.objects.create(
            title='测试文档', kind='GENERAL', active=True, state='READY', revision=1)

    def tearDown(self):
        rag.clear_corpus_cache()

    def test_matrix_normalization_keeps_scores_and_rejects_invalid_vectors(self):
        row = self.chunk('材料')
        for vector in [(3., 4.), (0., 0.), (float('inf'), 1.), (1., float('nan'))]:
            CyberChunk.objects.filter(pk=row.pk).update(embedding=struct.pack('<ff', *vector))
            if vector == (3., 4.):
                matrix = rag._build_corpus('GENERAL', 'test', 2).matrix
                self.assertEqual(matrix.tolist(), [[.6, .8]])
            else:
                with self.assertRaisesRegex(rag.providers.ProviderError, 'EMBEDDING_INVALID'):
                    rag._build_corpus('GENERAL', 'test', 2)

    @patch('apps.cyber.rag.rag_cache_enabled', return_value=True)
    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    def test_warm_named_law_filters_other_documents_and_rechecks_revision(self, *_):
        self.document.kind = 'LAW'
        self.document.title = '物业管理条例'
        self.document.save()
        self.chunk('第一条 物业退场必须交接。')
        other = CyberDocument.objects.create(title='民法典',kind='LAW',active=True,state='READY')
        self.document = other
        self.chunk('第一条 物业退场必须交接。')
        rag.search('物业服务',kind='LAW')
        query = '《物业管理条例》物业退场交接'
        with self.assertNumQueries(2):
            hits = rag.search(query,kind='LAW')
        self.assertEqual({h.title for h in hits}, {'物业管理条例'})
        CyberDocument.objects.filter(title='物业管理条例').update(active=False)
        self.assertFalse(rag.search(query,kind='LAW'))

    def chunk(self, text, number=0):
        return CyberChunk.objects.create(
            document=self.document, revision=1, chunk_no=number, text=text, locator=f'page:{number}',
            embedding=struct.pack('<ff', 1., 0.), dimension=2, model_fingerprint='test')

    @patch('apps.cyber.rag.rag_cache_enabled', return_value=True)
    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    def test_reuses_matrix_and_manual_clear_rebuilds(self, *_):
        self.chunk('物业退场事实')
        first = rag.search('物业退场', kind='GENERAL', limit=5)
        self.assertEqual([hit.text for hit in first], ['物业退场事实'])

        # 原地更新不触发信号；签名不变时缓存继续命中。
        CyberChunk.objects.filter(document=self.document).update(text='物业退场事实已变化')
        second = rag.search('物业退场', kind='GENERAL', limit=5)
        self.assertEqual([hit.text for hit in second], ['物业退场事实'])

        rag.clear_corpus_cache()
        third = rag.search('物业退场', kind='GENERAL', limit=5)
        self.assertEqual([hit.text for hit in third], ['物业退场事实已变化'])

    @patch('apps.cyber.rag.rag_cache_enabled', return_value=True)
    @patch('apps.cyber.providers.embed', return_value=[[1., 0.]])
    @patch('apps.cyber.providers.fingerprint', return_value='test')
    def test_new_chunk_invalidates_cache(self, *_):
        self.chunk('物业退场事实')
        rag.search('物业退场', kind='GENERAL', limit=5)
        self.chunk('另一条退场事实', number=1)
        self.assertEqual(rag._CORPUS_CACHE, {})

        hits = rag.search('物业退场', kind='GENERAL', limit=5)
        self.assertEqual({hit.text for hit in hits}, {'物业退场事实', '另一条退场事实'})
