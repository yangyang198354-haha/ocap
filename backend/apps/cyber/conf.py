"""MOD-407: provider config from DB (single row) with env fallback + short cache.

Capacity constants (MAX_FILE_BYTES / MAX_CHUNKS / MAX_QUEUED) are resolved lazily
via module __getattr__ (PEP 562): first access reads the DB row (env fallback),
caches for the process lifetime, so changes take effect on restart — without
querying the database during app initialization.
"""
import os
import threading
import time

NOTICE_VERSION = "2026-12-04"

def orchestration_config():
    bounds = {'deadline': (1, 300, 180), 'llm': (3, 24, 12), 'tools': (1, 16, 8), 'parallel': (1, 2, 2)}
    result = {}
    for key, (lo, hi, default) in bounds.items():
        try:
            value = int(os.environ.get('CYBER_BUDGET_' + key.upper(), default))
            result[key] = value if lo <= value <= hi else default
        except ValueError:
            result[key] = default
    return result


def retrieval_thresholds():
    import math
    values = []
    for name, default in [('COSINE', .65), ('COVERAGE', .5)]:
        try:
            value = float(os.environ.get('CYBER_RAG_' + name, default))
            values.append(value if math.isfinite(value) and 0 <= value <= 1 else default)
        except ValueError:
            values.append(default)
    return values


def rag_cache_enabled():
    """进程内 chunk 矩阵缓存；测试进程默认关闭，避免跨用例脏读。"""
    import sys
    default = '0' if 'test' in sys.argv else '1'
    return os.environ.get('CYBER_RAG_CACHE', default) == '1'


NOTICE = "赛博记录您的问题、实际发送的答复及疑似风险分析，仅管理员可查，保留180天，到期自动删除。分析是推断，不作处罚。提前删除请联系管理员并提供会话编号。"

_PROVIDER_KINDS = ("LLM", "EMBED", "ASR", "OCR")
_PROVIDER_KEYS = ("BASE_URL", "API_KEY", "MODEL")
_CACHE_TTL = 5.0  # [ASSUMPTION] IFC-422: provider changes propagate within one TTL (~immediate)
_cache_lock = threading.Lock()
_config_cache = {"value": None, "expires_at": 0.0}

# Capacity bounds (ADR-409): (min, max, default)
_CAPACITY_RANGES = {
    "max_file_bytes": (1024 * 1024, 60 * 1024 * 1024, 10 * 1024 * 1024),
    "max_chunks": (100, 20000, 5000),
    "max_queued": (1, 100, 20),
}
_capacity_lock = threading.Lock()
_capacity_cache = {}


def _env_provider_config():
    return {kind.lower(): {key.lower(): os.environ.get("CYBER_" + kind + "_" + key, "") for key in _PROVIDER_KEYS}
            for kind in _PROVIDER_KINDS}


def _env_capacity(field):
    lo, hi, default = _CAPACITY_RANGES[field]
    try:
        value = int(os.environ.get("CYBER_" + field.upper(), str(default)))
        return value if lo <= value <= hi else default
    except (TypeError, ValueError):
        return default


def _row_to_config(row):
    cfg = {}
    for kind in _PROVIDER_KINDS:
        k = kind.lower()
        cfg[k] = {"base_url": getattr(row, k + "_base_url", "") or "",
                  "api_key": getattr(row, k + "_api_key", "") or "",
                  "model": getattr(row, k + "_model", "") or ""}
    return {"hosts": row.hosts or "", "chat_provider": row.chat_provider, "deepseek_api_key": row.deepseek_api_key,
            "llm": cfg["llm"], "embed": cfg["embed"], "asr": cfg["asr"], "ocr": cfg["ocr"],
            "capacity": {"max_file_bytes": row.max_file_bytes, "max_chunks": row.max_chunks, "max_queued": row.max_queued}}


def _read_db_config():
    try:
        from apps.cyber.models import CyberProviderSetting
        row = CyberProviderSetting.objects.filter(pk=1).first()
        return _row_to_config(row) if row is not None else None
    except Exception:
        return None


def get_provider_config():
    """IFC-422: provider config dict (hosts + 4 providers + capacity); 5s cache, env fallback when row absent."""
    now = time.monotonic()
    with _cache_lock:
        cached = _config_cache["value"]
        if cached is not None and _config_cache["expires_at"] > now:
            return cached
    db_cfg = _read_db_config()
    if db_cfg is None:
        db_cfg = {"hosts": os.environ.get("CYBER_PROVIDER_HOSTS", ""), **_env_provider_config(),
                  "chat_provider": "doubao", "deepseek_api_key": "",
                  "capacity": {field: _env_capacity(field) for field in _CAPACITY_RANGES}}
    db_cfg = resolve_provider_config(db_cfg)
    with _cache_lock:
        _config_cache["value"] = db_cfg
        _config_cache["expires_at"] = time.monotonic() + _CACHE_TTL
    return db_cfg


ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"


def deepseek_preset():
    return {"base_url": DEEPSEEK_BASE_URL, "model": os.environ.get("CYBER_DEEPSEEK_MODEL", "deepseek-flash")}


def ark_presets():
    """Deployment-owned metadata; a key does not select a model or endpoint."""
    return {
        "llm": {"base_url": ARK_BASE_URL, "model": os.environ.get("CYBER_ARK_LLM_MODEL", "doubao-seed-2-1-pro-260915")},
        "embed": {"base_url": ARK_BASE_URL, "model": os.environ.get("CYBER_ARK_EMBED_MODEL", "doubao-embedding-vision-251215"),
                  "api_style": "doubao_multimodal"},
    }


def resolve_provider_config(cfg):
    # Explicit legacy endpoints remain supported for rollback. New installs use Ark/local.
    mode = os.environ.get("CYBER_PROVIDER_MODE", "")
    legacy = any(cfg.get(k, {}).get("base_url") not in (None, "", ARK_BASE_URL) for k in ("llm", "embed"))
    if mode == "legacy" or (not mode and legacy):
        return {**cfg, "mode": "legacy"}
    keys = {cfg.get(k, {}).get("api_key", "") for k in ("llm", "embed")} - {""}
    env_key = os.environ.get("CYBER_ARK_API_KEY", "")
    conflict = len(keys) > 1
    key = next(iter(keys)) if len(keys) == 1 else (env_key if not keys else "")
    result = {**cfg, "mode": "ark_local", "key_conflict": conflict, "hosts": "ark.cn-beijing.volces.com"}
    for kind, preset in ark_presets().items():
        result[kind] = {**preset, "api_key": key}
    selected = cfg.get("chat_provider", "doubao")
    result["chat_provider"] = selected
    result["doubao"] = dict(result["llm"])
    result["deepseek"] = {**deepseek_preset(), "api_key": cfg.get("deepseek_api_key", "")}
    if selected == "deepseek":
        result["llm"] = result["deepseek"]
        result["hosts"] += ",api.deepseek.com"
    return result


def invalidate_provider_config_cache():
    """Call after a successful PUT so the writing process sees new provider values immediately."""
    with _cache_lock:
        _config_cache["value"] = None
        _config_cache["expires_at"] = 0.0


def provider_config(kind):
    """IFC-423: {base_url, api_key, model} for a kind; empty values mean unconfigured (caller raises 503)."""
    cfg = get_provider_config()
    return cfg.get(kind.lower(), {"base_url": "", "api_key": "", "model": ""})


def mask_secret(value):
    """IFC-424: keep last 4 chars, replace the rest with '*'; empty -> ''; short values -> '****'."""
    if not value:
        return ""
    if len(value) <= 4:
        return "*" * 4
    return "*" * (len(value) - 4) + value[-4:]


def is_configured(cfg=None):
    """hosts non-empty and all four providers have base_url + api_key; model may be empty."""
    cfg = cfg or get_provider_config()
    if cfg.get("mode") == "ark_local":
        return not cfg.get("key_conflict") and all(all(cfg.get(k, {}).get(field) for field in ("base_url", "api_key", "model")) for k in ("llm", "embed"))
    if not (cfg.get("hosts") or "").strip():
        return False
    return all((cfg.get(k, {}).get("base_url") or "").strip() and (cfg.get(k, {}).get("api_key") or "").strip()
               for k in ("llm", "embed", "asr", "ocr"))


def _capacity_value(field):
    """Lazy, process-lifetime cached capacity: DB (if valid) -> env -> default. Never raises."""
    with _capacity_lock:
        if field in _capacity_cache:
            return _capacity_cache[field]
    lo, hi, default = _CAPACITY_RANGES[field]
    value = default
    try:
        from apps.cyber.models import CyberProviderSetting
        row = CyberProviderSetting.objects.filter(pk=1).values(field).first()
        if row and row.get(field) is not None:
            candidate = int(row[field])
            if lo <= candidate <= hi:
                value = candidate
            else:
                value = _env_capacity(field)
        else:
            value = _env_capacity(field)
    except Exception:
        value = _env_capacity(field)
    with _capacity_lock:
        _capacity_cache[field] = value
    return value


def __getattr__(name):
    # PEP 562: resolve capacity constants lazily (no DB access at import time).
    if name in ("MAX_FILE_BYTES", "MAX_CHUNKS", "MAX_QUEUED"):
        return _capacity_value(name.lower())
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
