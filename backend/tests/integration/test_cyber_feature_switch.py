import uuid
from unittest.mock import patch

from apps.cyber.models import CyberConfigAudit, CyberQuestion
from apps.cyber.jobs import claim_job, execute_job
from apps.registry.models import RegistryUnit
from apps.residency.models import Membership
from tests.support import ApiTestBase


class CyberFeatureSwitchTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.user, self.token = self.make_user()
        _, self.admin_token = self.make_admin()
        Membership.objects.create(user=self.user, unit=RegistryUnit.objects.create(specific_part='cyber-switch'),
                                  role='RESIDENT', source='REGISTRY')
        self.config = '/admin/cyber/feature-config'

    def test_admin_switch_is_persistent_and_blocks_resident_apis(self):
        self.assertEqual(self.api('get', self.config, token=self.admin_token).data, {'enabled': True})
        self.assertEqual(self.api('put', self.config, {'enabled': False}, token=self.token).status_code, 403)
        self.assertEqual(self.api('put', self.config, {'enabled': 'false'}, token=self.admin_token).status_code, 400)
        question = self.api('post', '/cyber/inquiries', {'inquiry': '公开资料', 'client_request_id': str(uuid.uuid4())}, token=self.token)
        self.assertEqual(question.status_code, 201)
        qid, sid = question.data['id'], question.data['meditation_id']
        stream = self.api('get', f'/cyber/inquiries/{qid}/response', token=self.token)
        self.assertEqual(stream.status_code, 200)
        iterator = iter(stream.streaming_content)
        self.assertIn(b'thinking', next(iterator))

        self.assertEqual(self.api('put', self.config, {'enabled': False}, token=self.admin_token).data, {'enabled': False})
        self.assertEqual(self.api('get', self.config, token=self.admin_token).data, {'enabled': False})
        capability = self.api('get', '/cyber/capabilities', token=self.token).data
        self.assertEqual((capability['enabled'], capability['eligible'], capability['gate']), (False, False, 'DISABLED'))
        self.assertIn(b'CYBER_DISABLED', b''.join(iterator))
        stream.close()
        for method, path, data in [
            ('post', '/cyber/inquiries', {}), ('post', '/cyber/transcriptions', {}),
            ('post', '/cyber/meditations', {}), ('get', '/cyber/meditations', None),
            ('get', f'/cyber/meditations/{sid}', None), ('put', f'/cyber/meditations/{sid}', {'title': '新标题'}),
            ('delete', f'/cyber/meditations/{sid}', None), ('get', f'/cyber/inquiries/{qid}/response', None),
        ]:
            response = self.api(method, path, data, token=self.token)
            self.assertEqual((response.status_code, response.data['code']), (403, 'CYBER_DISABLED'))
        self.assertTrue(CyberQuestion.objects.filter(pk=qid).exists())
        job = claim_job('QUESTION')
        with patch('apps.cyber.providers.chat') as chat:
            execute_job(job.pk, claimed=job)
        chat.assert_not_called()
        failed = CyberQuestion.objects.get(pk=qid)
        self.assertEqual(failed.state, 'FAILED')
        self.assertEqual(failed.events.get(type='error').payload['code'], 'CYBER_DISABLED')
        self.assertEqual(self.api('put', self.config, {'enabled': True}, token=self.admin_token).data, {'enabled': True})
        self.assertTrue(self.api('get', '/cyber/capabilities', token=self.token).data['eligible'])
        self.assertEqual(self.api('get', f'/cyber/meditations/{sid}', token=self.token).status_code, 200)
        self.assertEqual(CyberConfigAudit.objects.filter(action='FEATURE_CONFIG').count(), 2)
