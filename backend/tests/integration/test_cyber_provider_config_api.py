"""GROUP_D ocap_cyber_admin_config: 集成测试（AC-443~449）。

覆盖 4 个新端点的 API 契约：
  GET  /api/v1/admin/cyber/provider-config        掩码读取
  PUT  /api/v1/admin/cyber/provider-config        保存（空白 api_key 保持、容量越界 400、审计 [REDACTED]）
  POST /api/v1/admin/cyber/provider-config/restart  重启（202 受理 / 429 冷却 / 500 失败 / 400 非法目标）
  GET  /api/v1/admin/cyber/services/status        服务状态（永不抛）
  + 权限边界（非管理员 403 / 未登录 401）
  + 前后端契约测试（M-TE-010：解析 frontend api.js 的 cyberApi 调用 ↔ Django 路由）

setUp/tearDown 清空 conf 模块级缓存（provider 5s 缓存 + capacity 进程缓存），避免跨用例污染。
重启/状态的 subprocess 调用全部 mock（不依赖测试机 sudo/systemctl）。
"""
import os
import re
from pathlib import Path
from unittest.mock import patch

from django.test import tag
from django.urls import resolve, Resolver404

from apps.cyber import conf
from apps.cyber.models import CyberConfigAudit
from apps.cyber.views import ProviderConfig, Restart, ServicesStatus
from apps.core.errors import ApiError
from tests.support import ApiTestBase

FULL_CFG = {
    "hosts": "api.deepseek.com,api.openai.com",
    "llm": {"base_url": "https://api.deepseek.com", "api_key": "sk-deep-1234abcd", "model": "deepseek-chat"},
    "embed": {"base_url": "https://api.openai.com", "api_key": "sk-open-5678efgh", "model": "text-embedding-3-small"},
    "asr": {"base_url": "https://asr.example.com", "api_key": "sk-asr-9999zzzz", "model": "whisper-1"},
    "ocr": {"base_url": "https://ocr.example.com", "api_key": "sk-ocr-0000aaaa", "model": "gpt-4o"},
    "capacity": {"max_file_bytes": 5 * 1024 * 1024, "max_chunks": 8000, "max_queued": 15},
}


def _clear_env_and_caches():
    for k in list(os.environ):
        if k.startswith("CYBER_"):
            del os.environ[k]
    conf.invalidate_provider_config_cache()
    conf._capacity_cache.clear()


@tag("integration")
class ProviderConfigApiTests(ApiTestBase):
    """AC-443 / AC-444 / AC-446 / AC-447 / AC-448：配置读写端点。"""

    def setUp(self):
        super().setUp()
        _clear_env_and_caches()
        self.admin, self.admin_token = self.make_admin()

    def tearDown(self):
        _clear_env_and_caches()
        super().tearDown()

    def test_tc_int_pc_001_get_unconfigured_returns_masked_empty(self):
        """AC-443-01 / AC-448-01：未配置 → 200 configured=False，字段齐全且无明文。"""
        resp = self.api("get", "/admin/cyber/provider-config", token=self.admin_token)
        self.assert_ok(resp, 200)
        body = resp.json()
        self.assertFalse(body["configured"])
        self.assertEqual(body["hosts"], "ark.cn-beijing.volces.com")
        for kind in ("llm", "embed", "asr", "ocr"):
            self.assertEqual(body[kind]["base_url"], conf.ARK_BASE_URL if kind in ("llm", "embed") else "")
            self.assertEqual(body[kind]["api_key_masked"], "")
            self.assertEqual(body[kind]["model"], conf.ark_presets()[kind]["model"] if kind in ("llm", "embed") else "")
        # capacity 默认值
        self.assertEqual(body["capacity"]["max_chunks"], 5000)
        self.assertEqual(body["capacity"]["max_queued"], 20)
        self.assertEqual(body["capacity"]["max_file_bytes"], 10 * 1024 * 1024)

    def test_tc_int_pc_002_put_full_config_then_get_masked(self):
        """AC-443-01/02 / AC-446-01 / AC-447-01：保存后 GET 掩码回显，configured=True，审计 [REDACTED] 无明文。"""
        resp = self.api("put", "/admin/cyber/provider-config", FULL_CFG, token=self.admin_token)
        self.assert_ok(resp, 200)
        body = resp.json()
        self.assertTrue(body["configured"])
        # 明文不出现在响应体
        blob = str(body)
        for kind in ("llm", "embed", "asr", "ocr"):
            self.assertNotIn(FULL_CFG[kind]["api_key"], blob)
            self.assertEqual(body[kind]["api_key_masked"], conf.mask_secret(FULL_CFG[kind]["api_key"]))
            self.assertEqual(body[kind]["base_url"], FULL_CFG[kind]["base_url"])
        self.assertEqual(body["hosts"], FULL_CFG["hosts"])

        # 再次 GET 仍掩码、即时生效（缓存失效后读库）
        resp2 = self.api("get", "/admin/cyber/provider-config", token=self.admin_token)
        self.assert_ok(resp2, 200)
        self.assertTrue(resp2.json()["configured"])

        # 审计：SAVE_CONFIG 成功，detail 含 [REDACTED]，不含明文
        audit = CyberConfigAudit.objects.filter(action="SAVE_CONFIG").order_by("-created_at").first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.result, "SUCCESS")
        self.assertEqual(audit.actor_id, self.admin.id)
        self.assertIn("[REDACTED]", audit.detail)
        for kind in ("llm", "embed", "asr", "ocr"):
            self.assertNotIn(FULL_CFG[kind]["api_key"], audit.detail)

    def test_tc_int_pc_003_put_empty_api_key_keeps_existing(self):
        """AC-443-02：api_key 传空串不擦除现有值。"""
        self.api("put", "/admin/cyber/provider-config", FULL_CFG, token=self.admin_token)
        keep = {"llm": {"base_url": "https://api.deepseek.com", "api_key": "", "model": "deepseek-chat"}}
        resp = self.api("put", "/admin/cyber/provider-config", keep, token=self.admin_token)
        self.assert_ok(resp, 200)
        # 数据库中的密钥未被清空；审计 detail 不记 api_key 变更
        from apps.cyber.models import CyberProviderSetting
        row = CyberProviderSetting.objects.get(pk=1)
        self.assertEqual(row.llm_api_key, "sk-deep-1234abcd")
        last = CyberConfigAudit.objects.filter(action="SAVE_CONFIG").order_by("-created_at").first()
        self.assertNotIn("llm.api_key", last.detail)

    def test_tc_int_pc_004_put_invalid_url_http_400(self):
        """AC-443-04：base_url 非 https → 400 INVALID_URL。"""
        body = self.assert_error(
            self.api("put", "/admin/cyber/provider-config", {"llm": {"base_url": "http://x"}}, token=self.admin_token),
            400, "INVALID_URL")

    def test_tc_int_pc_005_put_capacity_out_of_bounds_400_details(self):
        """AC-443-04 / ADR-409：容量越界 → 400 INVALID_CAPACITY 带 details{field,min,max}。"""
        bad = {"capacity": {"max_chunks": 999999}}
        resp = self.api("put", "/admin/cyber/provider-config", bad, token=self.admin_token)
        body = self.assert_error(resp, 400, "INVALID_CAPACITY")
        self.assertEqual(body["details"]["field"], "max_chunks")
        self.assertEqual(body["details"]["min"], 100)
        self.assertEqual(body["details"]["max"], 20000)
        # 不写入：仍未配置
        self.assertFalse(conf.is_configured())

    def test_tc_int_pc_006_put_non_dict_body_400(self):
        """AC-443-04：请求体非对象 → 400。"""
        self.assert_error(self.api("put", "/admin/cyber/provider-config", ["not", "dict"], token=self.admin_token), 400)

    def test_tc_int_pc_007_put_hosts_only_audit_changed(self):
        """AC-447-01：仅改 hosts → 审计 changed=hosts，不涉及 api_key。"""
        resp = self.api("put", "/admin/cyber/provider-config", {"hosts": "only.host"}, token=self.admin_token)
        self.assert_ok(resp, 200)
        audit = CyberConfigAudit.objects.filter(action="SAVE_CONFIG").order_by("-created_at").first()
        self.assertEqual(audit.detail, "changed=hosts")


@tag("integration")
class ProviderConfigAuthTests(ApiTestBase):
    """AC-443-03 / AC-449-02：权限边界。"""

    def setUp(self):
        super().setUp()
        _clear_env_and_caches()
        self.admin, self.admin_token = self.make_admin()
        _, self.user_token = self.make_user()

    def tearDown(self):
        _clear_env_and_caches()
        super().tearDown()

    def test_tc_int_pc_008_member_forbidden_on_all_endpoints(self):
        """普通用户 GET/PUT/restart/status → 403；配置未变更、未产生重启审计。"""
        self.assert_error(self.api("get", "/admin/cyber/provider-config", token=self.user_token), 403, "FORBIDDEN")
        self.assert_error(self.api("put", "/admin/cyber/provider-config", FULL_CFG, token=self.user_token), 403, "FORBIDDEN")
        self.assert_error(self.api("post", "/admin/cyber/provider-config/restart", {"target": "worker"}, token=self.user_token), 403, "FORBIDDEN")
        self.assert_error(self.api("get", "/admin/cyber/services/status", token=self.user_token), 403, "FORBIDDEN")
        self.assertFalse(CyberConfigAudit.objects.exists())
        self.assertFalse(conf.is_configured())

    def test_tc_int_pc_009_unauthenticated_401(self):
        """未登录 → 401。"""
        self.assert_error(self.api("get", "/admin/cyber/provider-config"), 401, "UNAUTHORIZED")
        self.assert_error(self.api("put", "/admin/cyber/provider-config", FULL_CFG), 401, "UNAUTHORIZED")


@tag("integration")
class RestartApiTests(ApiTestBase):
    """AC-445 / AC-447-02：重启端点（subprocess 全部 mock）。"""

    def setUp(self):
        super().setUp()
        _clear_env_and_caches()
        self.admin, self.admin_token = self.make_admin()

    def tearDown(self):
        _clear_env_and_caches()
        super().tearDown()

    @patch("apps.cyber.services.restart_service")
    def test_tc_int_pc_010_restart_accepted_202(self, _mock):
        """AC-445-01 / AC-447-02：受理成功 → 202 {accepted,target}，写 ACCEPTED 审计。"""
        resp = self.api("post", "/admin/cyber/provider-config/restart", {"target": "worker"}, token=self.admin_token)
        self.assert_ok(resp, 202)
        body = resp.json()
        self.assertTrue(body["accepted"])
        self.assertEqual(body["target"], "worker")
        audit = CyberConfigAudit.objects.filter(action="RESTART").order_by("-created_at").first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.result, "ACCEPTED")
        self.assertEqual(audit.target, "worker")

    @patch("apps.cyber.services.restart_service")
    def test_tc_int_pc_011_restart_cooldown_429(self, _mock):
        """AC-445-03：30s 内重复 → 429 RESTART_COOLDOWN 带 retry_after，不二次触发。"""
        self.api("post", "/admin/cyber/provider-config/restart", {"target": "worker"}, token=self.admin_token)
        resp = self.api("post", "/admin/cyber/provider-config/restart", {"target": "all"}, token=self.admin_token)
        body = self.assert_error(resp, 429, "RESTART_COOLDOWN")
        self.assertIsInstance(body["details"]["retry_after"], int)
        self.assertTrue(0 < body["details"]["retry_after"] <= 31)
        # 仅一条 ACCEPTED（第二次被冷却拦截，未写审计）
        self.assertEqual(CyberConfigAudit.objects.filter(action="RESTART", result="ACCEPTED").count(), 1)

    @patch("apps.cyber.services.restart_service")
    def test_tc_int_pc_012_restart_failure_500_with_failed_audit(self, mock_restart):
        """AC-445-02 / AC-447-02：执行失败 → 500，同时写 ACCEPTED + FAILED 审计。"""
        mock_restart.side_effect = ApiError("RESTART_FAILED", "重启失败", 500)
        resp = self.api("post", "/admin/cyber/provider-config/restart", {"target": "all"}, token=self.admin_token)
        self.assert_error(resp, 500, "RESTART_FAILED")
        results = list(CyberConfigAudit.objects.filter(action="RESTART").order_by("created_at").values_list("result", flat=True))
        self.assertEqual(results, ["ACCEPTED", "FAILED"])

    def test_tc_int_pc_013_restart_invalid_target_400(self):
        """AC-449-03：非白名单目标 → 400 INVALID_TARGET，不调用 sudo。"""
        self.assert_error(self.api("post", "/admin/cyber/provider-config/restart", {"target": "freeark"}, token=self.admin_token), 400, "INVALID_TARGET")
        self.assertFalse(CyberConfigAudit.objects.exists())


@tag("integration")
class ServicesStatusApiTests(ApiTestBase):
    """AC-445-01：服务状态端点。"""

    def setUp(self):
        super().setUp()
        _clear_env_and_caches()
        self.admin, self.admin_token = self.make_admin()

    def tearDown(self):
        _clear_env_and_caches()
        super().tearDown()

    @patch("apps.cyber.services.service_status")
    def test_tc_int_pc_014_status_returns_active_flags(self, mock_status):
        mock_status.return_value = {"worker": {"active": True}, "backend": {"active": True}}
        resp = self.api("get", "/admin/cyber/services/status", token=self.admin_token)
        self.assert_ok(resp, 200)
        body = resp.json()
        self.assertIn("worker", body)
        self.assertIn("backend", body)
        self.assertTrue(body["worker"]["active"])


@tag("integration")
class FrontendBackendContractTests(ApiTestBase):
    """M-TE-010：解析 frontend api.js 的 cyberApi 调用，逐个对应到 Django 路由。"""

    EXPECTED = {
        ("get", "/admin/cyber/provider-config"): ProviderConfig,
        ("put", "/admin/cyber/provider-config"): ProviderConfig,
        ("post", "/admin/cyber/provider-config/restart"): Restart,
        ("get", "/admin/cyber/services/status"): ServicesStatus,
    }

    def _parse_cyber_api_calls(self):
        api_js = Path(__file__).resolve().parents[3] / "frontend" / "src" / "shared" / "api.js"
        self.assertTrue(api_js.exists(), f"前端 api.js 不存在：{api_js}")
        content = api_js.read_text(encoding="utf-8")
        start = content.index("export const cyberApi")
        end = content.index("\n}", start)
        block = content[start:end]
        return re.findall(r"adminHttp\.(get|post|put|patch|delete)\(['\"](/[^'\"]+)['\"]", block)

    def test_tc_int_pc_015_contract_frontend_calls_resolve_to_routes(self):
        """本专题 4 个 cyberApi 调用都能解析到后端路由且视图类匹配（基线调用忽略）。"""
        calls = set(self._parse_cyber_api_calls())
        # 4 个新调用必须存在于客户端
        missing = set(self.EXPECTED) - calls
        self.assertFalse(missing, f"客户端缺少调用：{missing}")
        for key, view_cls in self.EXPECTED.items():
            method, path = key
            try:
                match = resolve("/api/v1" + path)
            except Resolver404:
                self.fail(f"前端调用 {method} {path} 无对应后端路由")
            self.assertEqual(getattr(match.func, "view_class", None), view_cls,
                             f"{method} {path} 视图类不匹配")
