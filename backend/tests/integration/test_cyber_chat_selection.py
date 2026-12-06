import json
import os
from unittest.mock import patch
from tests.support import ApiTestBase
from apps.cyber import conf, providers
from apps.cyber.models import CyberProviderSetting, CyberConfigAudit


class ChatSelectionTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, {"CYBER_PROVIDER_MODE": "ark_local", "CYBER_ARK_API_KEY": "", "CYBER_DEEPSEEK_MODEL": "deepseek-flash"})
        env.start(); self.addCleanup(env.stop); self.addCleanup(conf.invalidate_provider_config_cache)
        conf.invalidate_provider_config_cache()
        _, self.token = self.make_admin()

    def save(self, payload):
        return self.api('put', '/admin/cyber/provider-config', payload, token=self.token)

    def test_independent_keys_switch_back_and_survive_blank_save(self):
        response = self.save({'api_key': 'ark-secret-1234', 'deepseek_api_key': 'ds-secret-5678', 'chat_provider': 'deepseek'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['configured'])
        self.assertEqual(response.data['llm']['model'], 'deepseek-flash')
        self.assertEqual(conf.provider_config('llm')['api_key'], 'ds-secret-5678')
        self.assertEqual(conf.provider_config('embed')['api_key'], 'ark-secret-1234')
        self.assertEqual(conf.provider_config('llm')['base_url'], 'https://api.deepseek.com')
        fingerprint = providers.fingerprint()
        self.save({'chat_provider': 'doubao', 'api_key': '', 'deepseek_api_key': ''})
        self.assertEqual(conf.provider_config('llm')['api_key'], 'ark-secret-1234')
        self.assertEqual(providers.fingerprint(), fingerprint)
        self.save({'chat_provider': 'deepseek'})
        self.assertEqual(conf.provider_config('llm')['api_key'], 'ds-secret-5678')
        row = CyberProviderSetting.objects.get(pk=1)
        self.assertEqual(row.llm_api_key, 'ark-secret-1234'); self.assertEqual(row.deepseek_api_key, 'ds-secret-5678')

    def test_no_implicit_key_reuse_and_embed_still_required(self):
        self.save({'api_key': 'ark-only', 'chat_provider': 'deepseek'})
        self.assertFalse(conf.is_configured()); self.assertEqual(conf.provider_config('llm')['api_key'], '')
        self.assertEqual(conf.provider_config('embed')['api_key'], 'ark-only')
        CyberProviderSetting.objects.all().delete(); conf.invalidate_provider_config_cache()
        self.save({'deepseek_api_key': 'ds-only', 'chat_provider': 'deepseek'})
        self.assertFalse(conf.is_configured()); self.assertEqual(conf.provider_config('embed')['api_key'], '')

    def test_defaults_preserve_existing_ark_and_local_recognizers(self):
        self.save({'api_key': 'old-ark-key'})
        self.assertEqual(conf.get_provider_config()['chat_provider'], 'doubao')
        self.save({'deepseek_api_key': 'ds-key', 'chat_provider': 'deepseek'})
        with patch('apps.cyber.local_client.infer', return_value='识别结果') as local:
            self.assertEqual(providers.transcribe(b'fake', 'audio/wav', 'voice.wav'), '识别结果')
            self.assertEqual(providers.ocr(b'fake', 'image/png'), '识别结果')
            self.assertEqual(local.call_count, 2)

    def test_keys_never_returned_or_logged_and_save_never_calls_providers(self):
        secrets = ('ark-private-1234', 'ds-private-5678')
        with patch.object(providers, 'chat') as chat, patch.object(providers, 'embed') as embed:
            response = self.save({'api_key': secrets[0], 'deepseek_api_key': secrets[1], 'chat_provider': 'deepseek'})
            chat.assert_not_called(); embed.assert_not_called()
        read = self.api('get', '/admin/cyber/provider-config', token=self.token)
        data = json.dumps([response.data, read.data]) + str(list(CyberConfigAudit.objects.values('detail')))
        for secret in secrets: self.assertNotIn(secret, data)
        self.assertEqual(read.data['api_key_masked'], conf.mask_secret(secrets[0]))
        self.assertEqual(read.data['deepseek']['api_key_masked'], conf.mask_secret(secrets[1]))
        self.assertIn('deepseek.api_key[REDACTED]', data)

    def test_invalid_inputs_are_atomic_and_do_not_create_settings(self):
        for payload in [{'chat_provider':'other'}, {'chat_provider':None}, {'chat_provider':[]}, {'deepseek_api_key':False}, {'deepseek_api_key':' padded '}, {'deepseek_api_key':'line\nbreak'}, {'deepseek_api_key':'x'*1025}, {'chat_provider':'deepseek','llm':{}}, {'deepseek_api_key':'key','hosts':'evil.test'}]:
            with self.subTest(payload=payload): self.assertEqual(self.save(payload).status_code,400)
        self.assertFalse(CyberProviderSetting.objects.exists())

    def test_unauthorized_read_and_write_denied(self):
        _, token = self.make_user()
        for method in ['get', 'put']:
            self.assertEqual(self.api(method,'/admin/cyber/provider-config',{'deepseek_api_key':'private'},token=token).status_code,403)
            self.assertEqual(self.api(method,'/admin/cyber/provider-config',{}).status_code,401)

    def test_ark_rotation_does_not_overwrite_deepseek_key(self):
        self.save({'api_key':'ark-old','deepseek_api_key':'ds-key','chat_provider':'deepseek'})
        self.save({'api_key':'ark-new'})
        self.assertEqual(conf.provider_config('llm')['api_key'],'ds-key')
        self.assertEqual(conf.provider_config('embed')['api_key'],'ark-new')

    def test_selected_provider_uses_compatible_chat_payload_without_exposing_reasoning(self):
        self.save({'api_key':'ark-key','deepseek_api_key':'ds-key','chat_provider':'deepseek'})
        with patch.object(providers,'_request',return_value={'choices':[{'message':{'content':'保护后的回答','reasoning_content':'内部推理'}}]}) as request:
            self.assertEqual(providers.chat([{'role':'user','content':'问题'}]),'保护后的回答')
            payload=request.call_args.args[2]
            self.assertEqual(payload['model'],'deepseek-flash'); self.assertEqual(payload['thinking'],{'type':'disabled'})
        self.save({'chat_provider':'doubao'})
        with patch.object(providers,'_request',return_value={'choices':[{'message':{'content':'回答'}}]}) as request:
            providers.chat([{'role':'user','content':'问题'}]); self.assertNotIn('thinking',request.call_args.args[2])

    def test_explicit_check_uses_selected_chat_and_existing_embedding(self):
        self.save({'api_key':'ark-key','deepseek_api_key':'ds-key','chat_provider':'deepseek'})
        calls=[]
        def reply(kind, endpoint, payload):
            calls.append((kind,conf.provider_config(kind)['base_url']))
            return {'choices':[{'message':{'content':'OK'}}]} if kind=='LLM' else {'data':{'embedding':[1,0]}}
        with patch.object(providers,'_request',side_effect=reply), patch('apps.cyber.local_client.local_status',return_value={}):
            response=self.api('post','/admin/cyber/provider-config/check',{},token=self.token)
            self.assertEqual(response.status_code,200); self.assertTrue(response.data['capabilities']['llm']['ready'])
        self.assertEqual(calls,[('LLM',conf.DEEPSEEK_BASE_URL),('EMBED',conf.ARK_BASE_URL)])
