import os
from unittest.mock import patch

from apps.cyber import rag
from apps.cyber.jobs import claim_job, execute_job
from apps.cyber.models import CyberBenchmark, CyberLabRun
from tests.e2e import test_cyber_journeys as fixtures


class LabTests(fixtures.CyberJourneyTests):
    url = '/admin/cyber/knowledge/lab'

    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, CYBER_LAB_USER_ID=str(self.user.pk))
        env.start()
        self.addCleanup(env.stop)
        rag.clear_corpus_cache()
        self.addCleanup(rag.clear_corpus_cache)

    def lab(self, data=None, status=200, suffix='', token=None):
        res = self.api('post' if data else 'get', self.url + suffix, data, token=token or self.admin_token)
        self.assertEqual(res.status_code, status, res.data)
        return res.data

    def test_lab_login_lock_only_blocks_designated_member(self):
        from apps.accounts.models import AdminAccount
        from apps.accounts.services import AccountService
        from rest_framework.exceptions import AuthenticationFailed
        with patch.dict(os.environ, CYBER_LAB_LOCK_LOGIN='1'):
            with self.assertRaises(AuthenticationFailed):
                AccountService.issue_token(self.user)
            admin = AdminAccount.objects.first()
            with patch.dict(os.environ, CYBER_LAB_USER_ID=str(admin.pk)):
                self.assertTrue(AccountService.issue_token(admin))
            with patch.dict(os.environ, CYBER_LAB_USER_ID='999999999'):
                self.assertTrue(AccountService.issue_token(self.user))

    def test_admin_and_input_boundaries(self):
        self.lab(status=403, token=self.token)
        self.lab(dict(action='run', mode='single', kind='other', query='a'), 400)
        self.lab(dict(action='add', target=True, kind='GENERAL', query='a'), 400)
        self.lab(dict(action='run', mode='full', query=' '), 400)
        with patch.dict(os.environ, CYBER_LAB_USER_ID=''):
            self.assertFalse(self.lab()['configured'])
            self.lab(dict(action='run', mode='full', query='a'), 409)
        self.assertFalse(CyberLabRun.objects.exists())

    def test_real_worker_switch_and_history(self):
        doc = self.upload_doc()
        for mode in ('single', 'full'):
            data = dict(action='run', mode=mode, kind='GENERAL', query='公开事实529')
            key = self.lab(data, 202)['id']
            self.lab(data, 409)
            run = CyberLabRun.objects.get(pk=key)
            self.assertTrue(run.question.session.hidden)
            self.assertEqual(run.question.user, self.user)
            suffix = '/' + str(key)
            self.lab(status=404, suffix=suffix, token=self.make_admin()[1])
            self.assertEqual(self.api('get', '/admin/cyber/audits' + suffix, token=self.admin_token).status_code, 404)
            self.assertEqual(self.api('get', '/cyber/inquiries' + suffix + '/response', token=self.token).status_code, 404)
            job = claim_job('QUESTION')
            self.assertEqual(job.object_id, str(key))
            execute_job(job.pk)
            result = self.lab(suffix=suffix)
            self.assertEqual(result['state'], 'COMPLETE', result)
            self.assertTrue(result['answer'])
            self.assertEqual(result['tasks'][0]['domain'], 'GENERAL')
            self.assertTrue(result['retrieval'][0]['hits'])
            self.assertTrue(result['timings'])
            self.assertEqual(result['stages']['publish'], 'COMPLETE')
            self.assertIn('publish', result['timings'])
        self.assertEqual(len(self.lab()['history']), 2)
        doc.active = False
        doc.save()
        self.lab(status=409, suffix=suffix)
        self.assertFalse(CyberBenchmark.objects.exists())

    def test_missing_original_is_not_a_miss(self):
        self.lab(dict(action='add', target=None, title='缺失验收单', query='维修验收', kind='CASE'))
        row = self.lab()['cases'][0]
        self.lab(dict(row, action='benchmark'), 409)
        self.lab(dict(row, action='task'))
        row = self.lab()['cases'][0]
        self.assertTrue(row['task'])
        self.assertIsNone(row['checked_at'])
        doc = self.upload_doc(kind='CASE')
        self.lab(dict(row, target=doc.pk, action='edit'))
        self.assertEqual(self.lab()['cases'][0]['target'], doc.pk)

    def test_feedback_loop(self):
        doc = self.upload_doc(title='小区管理规约', kind='CASE')
        data = dict(action='add', target=doc.pk, kind='GENERAL', query='公开事实529')
        key = self.lab(data)['id']
        self.lab(data, 409)
        self.assertFalse(self.lab()['cases'][0]['checked_at'])
        self.assertEqual(self.lab()['counts']['GENERAL'], 0)
        test = dict(action='benchmark', id=key, version=1)
        self.assertEqual(self.lab(test)['rank'], 0)
        self.lab(test, 409)
        suggestion = self.lab()['suggestions'][0]
        self.assertEqual(suggestion['missed'], 1)
        self.assertEqual(suggestion['title_terms'], ['管理规约'])
        for action in ('task', 'ignore', 'restore'):
            self.lab(dict(suggestion, action=action))
            self.assertEqual(self.lab()['suggestions'][0]['ignored'], action == 'ignore')
        self.assertTrue(self.lab()['cases'][0]['task'])
        response = self.api('post', f'/admin/cyber/documents/{doc.pk}/governance',
                            dict(action='links', locations={'CASE': None, 'GENERAL': None},
                                 expected_version=doc.version), token=self.admin_token)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.lab()['suggestions'])
        self.assertTrue(self.lab()['cases'][0]['stale'])
        test['version'] = 2
        with patch.object(rag, 'search', side_effect=RuntimeError):
            self.lab(test, 503)
        self.assertEqual(self.lab(test)['rank'], 1)
        row = self.lab()['cases'][0]
        self.assertEqual(row['previous'], 0)
        self.assertFalse(row['stale'])
        self.assertFalse(row['task'])
        self.assertEqual(row['result']['hits'][0]['id'], doc.pk)
        self.lab(dict(data, action='edit', id=key, version=3, query='新问题'))
        self.assertFalse(self.lab()['cases'][0]['result'])
        self.lab(dict(action='archive', id=key, version=4))
        self.assertFalse(self.lab()['cases'])
