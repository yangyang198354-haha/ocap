import json
import os
from unittest.mock import patch

from tests.support import ApiTestBase
from apps.cyber import conf, providers
from apps.cyber.models import CyberProviderSetting, CyberConfigAudit


class ArkLocalConfigTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        self.environment = patch.dict(os.environ, {"CYBER_PROVIDER_MODE": "ark_local", "CYBER_ARK_API_KEY": ""})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.addCleanup(conf.invalidate_provider_config_cache)
        conf.invalidate_provider_config_cache()
        self.admin, self.token = self.make_admin()

    def test_one_key_save_preserves_blank_and_never_returns_or_audits_secret(self):
        secret = "ark-test-key-123456"
        with patch.object(providers, 'chat') as chat, patch.object(providers, 'embed') as embed:
            response = self.api('put', '/admin/cyber/provider-config', {'api_key': secret}, token=self.token)
            self.assertEqual(response.status_code, 200)
            chat.assert_not_called(); embed.assert_not_called()
        body = response.json()
        self.assertTrue(body['configured'])
        self.assertEqual(body['mode'], 'ark_local')
        self.assertNotIn(secret, json.dumps(body))
        row = CyberProviderSetting.objects.get(pk=1)
        self.assertEqual(row.llm_api_key, secret)
        self.assertEqual(row.embed_api_key, secret)
        self.assertEqual(row.asr_api_key, '')
        self.api('put', '/admin/cyber/provider-config', {'api_key': ''}, token=self.token)
        row.refresh_from_db()
        self.assertEqual(row.embed_api_key, secret)
        self.assertNotIn(secret, str(list(CyberConfigAudit.objects.values('detail'))))

    def test_conflicting_legacy_keys_fail_closed_until_explicit_replacement(self):
        CyberProviderSetting.objects.create(llm_api_key='first', embed_api_key='second')
        cfg = conf.get_provider_config()
        self.assertTrue(cfg['key_conflict']); self.assertFalse(conf.is_configured(cfg))
        with self.assertRaises(providers.ProviderError):
            providers.chat([{'role':'user','content':'test'}])
        response = self.api('put', '/admin/cyber/provider-config', {'api_key': 'new-unified-key'}, token=self.token)
        self.assertTrue(response.json()['configured'])
        self.assertFalse(response.json()['key_conflict'])

    def test_models_are_required_and_local_recognizers_need_no_cloud_key(self):
        self.api('put', '/admin/cyber/provider-config', {'api_key':'key'}, token=self.token)
        with patch.dict(os.environ, {'CYBER_ARK_LLM_MODEL':''}):
            conf.invalidate_provider_config_cache()
            self.assertFalse(conf.is_configured())
        with patch('apps.cyber.local_client.infer', return_value='本地识别结果') as infer:
            self.assertEqual(providers.transcribe(b'fake', 'audio/wav', 'voice.wav'), '本地识别结果')
            self.assertEqual(providers.ocr(b'fake', 'image/png'), '本地识别结果')
            self.assertEqual([call.args[0] for call in infer.call_args_list], ['asr', 'ocr'])

    def test_explicit_check_is_authorized_throttled_and_only_sends_fixed_text(self):
        self.api('put', '/admin/cyber/provider-config', {'api_key':'key'}, token=self.token)
        with patch.object(providers, 'chat', return_value='OK') as chat, patch.object(providers, 'embed', return_value=[[1,0]]) as embed, patch('apps.cyber.local_client.local_status', return_value={'asr':{'ready':True},'ocr':{'ready':True}}):
            response = self.api('post', '/admin/cyber/provider-config/check', {}, token=self.token)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()['capabilities']['embed']['ready'])
            self.assertEqual(embed.call_args.args[0], ['连接测试'])
            self.assertEqual(chat.call_count, 1)
            self.assertEqual(self.api('post','/admin/cyber/provider-config/check',{},token=self.token).status_code,429)
        _, ordinary = self.make_user()
        self.assertEqual(self.api('post','/admin/cyber/provider-config/check',{},token=ordinary).status_code,403)
        self.assertEqual(self.api('post','/admin/cyber/provider-config/check',{}).status_code,401)

    def test_invalid_or_mixed_key_payload_does_not_write(self):
        for payload in [{'api_key':' padded '},{'api_key':'line\nbreak'},{'api_key':False},{'api_key':'key','llm':{}}]:
            with self.subTest(payload=payload):
                self.assertEqual(self.api('put','/admin/cyber/provider-config',payload,token=self.token).status_code,400)
        self.assertFalse(CyberProviderSetting.objects.exists())

    def test_multimodal_embedding_preserves_order_and_rejects_dimension_changes(self):
        self.api('put', '/admin/cyber/provider-config', {'api_key':'key'}, token=self.token)
        with patch.object(providers, '_request', side_effect=[{'data':{'embedding':[3.,4.]}},{'data':{'embedding':[0.,2.]}}]) as request:
            self.assertEqual(providers.embed(['first','second']), [[.6,.8],[0.,1.]])
            self.assertEqual(request.call_args_list[0].args[1], '/embeddings/multimodal')
            self.assertEqual(request.call_args_list[1].args[2]['input'], [{'type':'text','text':'second'}])
        for responses in [[{'data':{'embedding':[1.,0.]}},{'data':{'embedding':[1.,0.,0.]}}], [{'data':[]}]]:
            with patch.object(providers,'_request',side_effect=responses), self.assertRaises(providers.ProviderError):
                providers.embed(['a','b'])

    def test_provider_fingerprint_covers_api_style(self):
        base={'base_url':conf.ARK_BASE_URL,'model':'same-model','api_key':'key'}
        with patch.object(providers,'provider_config',return_value=base):
            original=providers.fingerprint()
        with patch.object(providers,'provider_config',return_value={**base,'api_style':'doubao_multimodal'}):
            self.assertNotEqual(original,providers.fingerprint())
