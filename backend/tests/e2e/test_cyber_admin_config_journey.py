"""GROUP_D ocap_cyber_admin_config: E2E 旅程测试（critical path）。

项目无浏览器 E2E 框架，按 M-TE-043 以多步 API 旅程替代；e2e 报告首行声明口径。

TC-E2E-PC-001：critical path — 管理员从未配置 → 保存全量配置 → 掩码回显 → 即时生效 → 重启受理 → 服务状态 → 审计闭环。覆盖 Must Have 故事 US-419/420/421/423/424/425。
TC-E2E-PC-002：容量参数需重启生效（AC-445-01）— PUT 后 _capacity_cache 不失效，进程内仍读旧值，清缓存（模拟重启）后才读到新值。
TC-E2E-PC-003：非管理员旅程被拒（AC-443-03 / AC-449-02）— 普通用户全端点 403，配置与审计不变。
"""
import os
from unittest.mock import patch

from django.test import tag

from apps.cyber import conf
from apps.cyber.models import CyberConfigAudit, CyberProviderSetting
from tests.support import ApiTestBase
from tests.integration.test_cyber_provider_config_api import FULL_CFG


def _clear_env_and_caches():
    for k in list(os.environ):
        if k.startswith("CYBER_"):
            del os.environ[k]
    conf.invalidate_provider_config_cache()
    conf._capacity_cache.clear()


@tag("e2e")
class CyberAdminConfigJourneyTests(ApiTestBase):
    """critical path：管理员配置赛博供应方并重启生效的完整旅程。"""

    def setUp(self):
        super().setUp()
        _clear_env_and_caches()
        self.admin, self.admin_token = self.make_admin()

    def tearDown(self):
        _clear_env_and_caches()
        super().tearDown()

    @patch("apps.cyber.services.service_status")
    @patch("apps.cyber.services.restart_service")
    def test_tc_e2e_pc_001_admin_configure_and_restart_journey(self, mock_restart, mock_status):
        # 1. 未配置状态
        resp = self.api("get", "/admin/cyber/provider-config", token=self.admin_token)
        self.assert_ok(resp, 200)
        self.assertFalse(resp.json()["configured"])

        # 2. 保存全量配置
        resp = self.api("put", "/admin/cyber/provider-config", FULL_CFG, token=self.admin_token)
        self.assert_ok(resp, 200)
        saved = resp.json()
        self.assertTrue(saved["configured"])

        # 3. 掩码回显 + 无明文
        blob = str(saved)
        for kind in ("llm", "embed", "asr", "ocr"):
            self.assertNotIn(FULL_CFG[kind]["api_key"], blob)
            self.assertEqual(saved[kind]["api_key_masked"], conf.mask_secret(FULL_CFG[kind]["api_key"]))

        # 4. 即时生效（AC-444）：同进程未重启，缓存失效后读到新密钥
        live = conf.provider_config("llm")
        self.assertEqual(live["base_url"], "https://api.deepseek.com")
        self.assertEqual(live["api_key"], "sk-deep-1234abcd")
        self.assertTrue(conf.is_configured())  # AC-448-02：配置完整不再 503

        # 5. 重启受理（AC-445-01 / AC-447-02）
        mock_restart.return_value = None
        resp = self.api("post", "/admin/cyber/provider-config/restart", {"target": "worker"}, token=self.admin_token)
        self.assert_ok(resp, 202)
        self.assertTrue(resp.json()["accepted"])
        mock_restart.assert_called_once_with("worker")

        # 6. 服务状态
        mock_status.return_value = {"worker": {"active": True}, "backend": {"active": True}}
        resp = self.api("get", "/admin/cyber/services/status", token=self.admin_token)
        self.assert_ok(resp, 200)
        self.assertTrue(resp.json()["worker"]["active"])

        # 7. 审计闭环（AC-447）：SAVE_CONFIG + RESTART，无明文
        actions = list(CyberConfigAudit.objects.order_by("created_at").values_list("action", "result", "detail"))
        self.assertTrue(any(a[0] == "SAVE_CONFIG" and a[1] == "SUCCESS" for a in actions))
        self.assertTrue(any(a[0] == "RESTART" and a[1] == "ACCEPTED" for a in actions))
        for _, _, detail in actions:
            self.assertNotIn("sk-deep-1234abcd", detail)
            self.assertNotIn("sk-open-5678efgh", detail)
        # 保存审计对密钥做了 [REDACTED]
        save_detail = next(a[2] for a in actions if a[0] == "SAVE_CONFIG")
        self.assertIn("[REDACTED]", save_detail)

    def test_tc_e2e_pc_002_capacity_change_requires_restart(self):
        """AC-445-01：容量改后持久化，但进程内缓存不失效 → 需重启才生效。"""
        _clear_env_and_caches()
        # 首次访问缓存默认值（无 DB 行 → 默认 5000）
        self.assertEqual(conf.MAX_CHUNKS, 5000)
        self.assertIn("max_chunks", conf._capacity_cache)
        self.assertEqual(conf._capacity_cache["max_chunks"], 5000)

        # 保存新容量
        resp = self.api("put", "/admin/cyber/provider-config", {"capacity": {"max_chunks": 9999}}, token=self.admin_token)
        self.assert_ok(resp, 200)
        row = CyberProviderSetting.objects.get(pk=1)
        self.assertEqual(row.max_chunks, 9999)

        # 进程内容量缓存未被 PUT 失效 → 仍读旧值（证明需重启）
        self.assertEqual(conf._capacity_cache["max_chunks"], 5000)
        self.assertEqual(conf.MAX_CHUNKS, 5000)

        # 模拟重启：清缓存后重新读取 → 新值生效
        conf._capacity_cache.clear()
        self.assertEqual(conf.MAX_CHUNKS, 9999)


@tag("e2e")
class CyberAdminConfigForbiddenJourneyTests(ApiTestBase):
    """AC-443-03 / AC-449-02：非管理员旅程。"""

    def setUp(self):
        super().setUp()
        _clear_env_and_caches()
        self.admin, self.admin_token = self.make_admin()
        _, self.user_token = self.make_user()
        # 先由管理员建立一份配置，便于断言“未变更”
        self.api("put", "/admin/cyber/provider-config", FULL_CFG, token=self.admin_token)
        self._baseline_count = CyberConfigAudit.objects.count()
        self._baseline_row = CyberProviderSetting.objects.get(pk=1)

    def tearDown(self):
        _clear_env_and_caches()
        super().tearDown()

    def test_tc_e2e_pc_003_member_cannot_configure_or_restart(self):
        self.assert_error(self.api("get", "/admin/cyber/provider-config", token=self.user_token), 403)
        self.assert_error(self.api("put", "/admin/cyber/provider-config", {"hosts": "evil"}, token=self.user_token), 403)
        self.assert_error(self.api("post", "/admin/cyber/provider-config/restart", {"target": "worker"}, token=self.user_token), 403)
        self.assert_error(self.api("get", "/admin/cyber/services/status", token=self.user_token), 403)
        # 配置未被改动，未产生新审计
        row = CyberProviderSetting.objects.get(pk=1)
        self.assertEqual(row.hosts, self._baseline_row.hosts)
        self.assertEqual(row.llm_api_key, self._baseline_row.llm_api_key)
        self.assertEqual(CyberConfigAudit.objects.count(), self._baseline_count)
