"""GROUP_D ocap_cyber_admin_config: 单元测试（AC-443~449）。

覆盖：掩码 / 输入校验 / 配置读取（DB+缓存+env 回退）/ 懒加载容量 / 服务重启与状态 / 未配置 503 降级。
纯函数用 SimpleTestCase；触及 conf 缓存或 DB 的用 TestCase，并在 setUp 清空模块级缓存，避免跨用例污染。
"""
import os
import subprocess
from unittest.mock import patch

from django.db import models
from django.test import SimpleTestCase, TestCase, tag

from apps.cyber import conf
from apps.cyber import providers
from apps.cyber.models import CyberProviderSetting
from apps.cyber.serializers import serialize_config, parse_config_input
from apps.cyber.services import restart_service, service_status, last_restart_accepted_at
from apps.core.errors import ApiError

FULL_CFG = {
    "hosts": "api.deepseek.com,api.openai.com",
    "llm": {"base_url": "https://api.deepseek.com", "api_key": "sk-deep-1234abcd", "model": "deepseek-chat"},
    "embed": {"base_url": "https://api.openai.com", "api_key": "sk-open-5678efgh", "model": "text-embedding-3-small"},
    "asr": {"base_url": "https://asr.example.com", "api_key": "sk-asr-9999zzzz", "model": "whisper-1"},
    "ocr": {"base_url": "https://ocr.example.com", "api_key": "sk-ocr-0000aaaa", "model": "gpt-4o"},
    "capacity": {"max_file_bytes": 5 * 1024 * 1024, "max_chunks": 8000, "max_queued": 15},
}


@tag("unit")
class ProviderConfigPureTests(SimpleTestCase):
    """AC-446 / AC-443-04 / AC-445：纯函数，不碰 DB。"""

    def test_tc_unit_pc_001_mask_secret(self):
        """AC-446-01：空→空，≤4 位全掩码，>4 位保留末 4。"""
        self.assertEqual(conf.mask_secret(""), "")
        self.assertEqual(conf.mask_secret("1234"), "****")
        self.assertEqual(conf.mask_secret("12345"), "*2345")
        self.assertEqual(conf.mask_secret("abcdefghij"), "******ghij")

    def test_tc_unit_pc_002_serialize_never_plaintext(self):
        """AC-446-01/AC-443-01：serialize_config 不回显明文，api_key_masked 正确。"""
        out = serialize_config(FULL_CFG)
        blob = str(out)
        for kind in ("llm", "embed", "asr", "ocr"):
            plaintext = FULL_CFG[kind]["api_key"]
            self.assertNotIn(plaintext, blob)
            self.assertEqual(out[kind]["api_key_masked"], conf.mask_secret(plaintext))
        self.assertTrue(out["configured"])

    def test_tc_unit_pc_003_parse_url_must_be_https(self):
        """AC-443-04：base_url 非 https / 含账号/查询/片段 / 空 → 400。"""
        for bad in ("http://x", "https://x?q=1", "https://x#frag", "https://user:pw@x", ""):
            with self.subTest(bad=bad):
                with self.assertRaises(ApiError):
                    parse_config_input({"llm": {"base_url": bad}})

    def test_tc_unit_pc_004_parse_url_accepts_https(self):
        changes = parse_config_input({"llm": {"base_url": "https://api.example.com/v1"}})
        self.assertEqual(changes["llm"]["base_url"], "https://api.example.com/v1")

    def test_tc_unit_pc_005_parse_empty_api_key_means_keep(self):
        """AC-443-02：api_key 空串不被校验拒绝（视图据此保持现有值，不擦除）。"""
        changes = parse_config_input({"llm": {"base_url": "https://x", "api_key": ""}})
        self.assertIn("api_key", changes["llm"])
        self.assertEqual(changes["llm"]["api_key"], "")

    def test_tc_unit_pc_006_parse_capacity_bounds(self):
        """AC-443-04/ADR-409：容量在界内接受，越界/非整数→400 带 details。"""
        self.assertEqual(parse_config_input({"capacity": {"max_chunks": 100}})["capacity"]["max_chunks"], 100)
        for bad in (0, 20001, "abc"):
            with self.subTest(bad=bad):
                with self.assertRaises(ApiError):
                    parse_config_input({"capacity": {"max_chunks": bad}})
        try:
            parse_config_input({"capacity": {"max_file_bytes": 1}})
        except ApiError as exc:
            self.assertEqual(exc.details["field"], "max_file_bytes")
            self.assertEqual(exc.details["min"], 1024 * 1024)
            self.assertEqual(exc.details["max"], 60 * 1024 * 1024)
        else:
            self.fail("越界容量应抛 ApiError")

    @patch("apps.cyber.services.subprocess.run")
    def test_tc_unit_pc_007_restart_service_success(self, run):
        """AC-445-01：包装脚本退出 0 → 不抛异常。"""
        run.return_value = subprocess.CompletedProcess(args=[], returncode=0)
        restart_service("worker")  # 不抛即通过
        self.assertEqual(run.call_args.args[0], ["sudo", "/usr/local/sbin/ocap-cyber-restart", "worker"])

    @patch("apps.cyber.services.subprocess.run")
    def test_tc_unit_pc_008_restart_service_failure_raises(self, run):
        """AC-445-02：退出码非 0 / 超时 / OSError → ApiError 500。"""
        run.return_value = subprocess.CompletedProcess(args=[], returncode=1)
        with self.assertRaises(ApiError):
            restart_service("all")
        run.side_effect = subprocess.TimeoutExpired(cmd=[], timeout=10)
        with self.assertRaises(ApiError):
            restart_service("worker")
        run.side_effect = OSError("no sudo")
        with self.assertRaises(ApiError):
            restart_service("worker")

    def test_tc_unit_pc_009_restart_rejects_non_whitelisted_target(self):
        """AC-449-03：非白名单目标直接拒绝，不调用 sudo。"""
        for bad in ("freeark", "nginx", "all; rm -rf /", ""):
            with self.subTest(bad=bad):
                with self.assertRaises(ApiError):
                    restart_service(bad)

    @patch("apps.cyber.services.subprocess.run")
    def test_tc_unit_pc_010_service_status_never_raises(self, run):
        """AC-445-01：systemctl 缺失/失败时返回 active=False，不抛异常。"""
        run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout="active\n")
        self.assertEqual(service_status()["worker"]["active"], True)
        run.side_effect = OSError("no systemctl")
        result = service_status()
        self.assertFalse(result["worker"]["active"])
        self.assertFalse(result["backend"]["active"])


@tag("unit")
class ProviderConfigDbTests(TestCase):
    """AC-443 / AC-444 / AC-448：触及 DB 与模块级缓存，setUp 清空缓存。"""

    def setUp(self):
        super().setUp()
        conf.invalidate_provider_config_cache()
        conf._capacity_cache.clear()

    def tearDown(self):
        conf.invalidate_provider_config_cache()
        conf._capacity_cache.clear()
        super().tearDown()

    def test_tc_unit_pc_011_empty_db_uses_env_fallback(self):
        """AC-444/AC-448：无 DB 行时回退 env（无 env 则全空），configured=False。"""
        with patch.dict(os.environ, {}, clear=False):
            # 清掉可能残留的 CYBER_* 键
            for k in list(os.environ):
                if k.startswith("CYBER_"):
                    del os.environ[k]
            cfg = conf.get_provider_config()
        self.assertFalse(conf.is_configured(cfg))
        self.assertEqual(cfg["llm"]["base_url"], conf.ARK_BASE_URL)
        self.assertEqual(cfg["capacity"]["max_chunks"], 5000)  # 默认

    def test_tc_unit_pc_012_db_row_wins_and_caches(self):
        """AC-444：DB 行存在时读取其值；5s 内缓存命中（不重复读库）。"""
        CyberProviderSetting.objects.create(pk=1, hosts="h1", llm_base_url="https://a", llm_api_key="k1")
        cfg = conf.get_provider_config()
        self.assertEqual(cfg["hosts"], "h1")
        self.assertEqual(cfg["llm"]["base_url"], "https://a")
        # 直接改库不失效缓存 → 仍读旧值（证明缓存生效）
        CyberProviderSetting.objects.filter(pk=1).update(hosts="h2")
        self.assertEqual(conf.get_provider_config()["hosts"], "h1")
        conf.invalidate_provider_config_cache()
        self.assertEqual(conf.get_provider_config()["hosts"], "h2")

    def test_tc_unit_pc_013_is_configured_requires_all_four(self):
        """AC-448：仅部分配置 → 未配置；四类齐全+白名单 → 已配置。"""
        CyberProviderSetting.objects.create(pk=1, hosts="h", llm_base_url="https://a", llm_api_key="k")
        self.assertFalse(conf.is_configured())
        CyberProviderSetting.objects.filter(pk=1).update(
            embed_base_url="https://b", embed_api_key="k",
            asr_base_url="https://c", asr_api_key="k",
            ocr_base_url="https://d", ocr_api_key="k")
        conf.invalidate_provider_config_cache()
        self.assertTrue(conf.is_configured())

    def test_tc_unit_pc_014_lazy_capacity_default_and_env(self):
        """AC-445-01：容量懒加载默认值；env 在界内覆盖；越界钳制到默认。"""
        self.assertEqual(conf.MAX_CHUNKS, 5000)
        conf._capacity_cache.clear()
        with patch.dict(os.environ, {"CYBER_MAX_CHUNKS": "9999"}):
            self.assertEqual(conf.MAX_CHUNKS, 9999)
        conf._capacity_cache.clear()
        with patch.dict(os.environ, {"CYBER_MAX_CHUNKS": "999999"}):  # 越界
            self.assertEqual(conf.MAX_CHUNKS, 5000)

    def test_tc_unit_pc_015_unconfigured_provider_raises_not_configured(self):
        """AC-448-01：未配置时调用供应方抛 PROVIDER_NOT_CONFIGURED（→503 降级，不崩溃）。"""
        with patch.dict(os.environ, {}, clear=False):
            for k in list(os.environ):
                if k.startswith("CYBER_"):
                    del os.environ[k]
            conf.invalidate_provider_config_cache()
            with self.assertRaises(providers.ProviderError) as ctx:
                providers._request("LLM", "/chat/completions", {"model": "x", "messages": []})
            self.assertEqual(ctx.exception.args[0], "PROVIDER_NOT_CONFIGURED")

    def test_tc_unit_pc_016_cooldown_returns_none_without_audit(self):
        """AC-445-03：无 ACCEPTED 重启审计时冷却基准为 None。"""
        self.assertIsNone(last_restart_accepted_at())


@tag("unit")
class ProviderConfigModelFieldTypeTests(SimpleTestCase):
    """回归守卫：CyberProviderSetting 的长字符串字段必须是 TextField。

    MySQL utf8mb4 下行大小上限 65535 字节。若 hosts/base_url/api_key 退化为
    CharField(4096/2048/1024)，9 个字段合计会超限导致迁移 1118 失败（SQLite 无
    此限制，单靠功能测试无法捕获，故在此静态断言字段类型）。
    """

    TEXT_FIELDS = (
        "hosts", "llm_base_url", "llm_api_key",
        "embed_base_url", "embed_api_key",
        "asr_base_url", "asr_api_key",
        "ocr_base_url", "ocr_api_key",
    )
    CHAR_FIELDS = ("llm_model", "embed_model", "asr_model", "ocr_model")

    def test_large_config_fields_are_textfield(self):
        for name in self.TEXT_FIELDS:
            field = CyberProviderSetting._meta.get_field(name)
            self.assertIsInstance(field, models.TextField, msg=f"{name} 应为 TextField 以防 MySQL 行超限")
            self.assertFalse(hasattr(field, "max_length") and field.max_length,
                             msg=f"{name} 不应有 max_length 约束（TextField 无行大小上限）")

    def test_model_name_fields_remain_charfield(self):
        for name in self.CHAR_FIELDS:
            field = CyberProviderSetting._meta.get_field(name)
            self.assertIsInstance(field, models.CharField, msg=f"{name} 应保持 CharField(max_length=128)")
            self.assertEqual(field.max_length, 128)
