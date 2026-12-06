"""MOD-408 / IFC-418,419: provider config serialization + input validation (masked read, blank-means-keep)."""
from urllib.parse import urlsplit

from apps.core.errors import ApiError
from .conf import mask_secret, is_configured, _CAPACITY_RANGES

KINDS = ("llm", "embed", "asr", "ocr")


def _validate_url(value):
    if not isinstance(value, str) or not value:
        raise ApiError("INVALID_URL", "base_url 不能为空")
    if len(value) > 2048:
        raise ApiError("INVALID_URL", "base_url 过长")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ApiError("INVALID_URL", "base_url 须为 https 且不含账号、查询或片段")
    return value


def serialize_config(cfg):
    """IFC-418: build masked ProviderConfigOut; api_key never returned in plaintext."""
    out = {"configured": is_configured(cfg), "hosts": cfg.get("hosts", "") or ""}
    out["mode"] = cfg.get("mode", "legacy")
    out["key_conflict"] = bool(cfg.get("key_conflict"))
    out["api_key_masked"] = mask_secret(cfg.get("doubao", cfg.get("llm", {})).get("api_key", "")) if not out["key_conflict"] else ""
    for kind in KINDS:
        entry = cfg.get(kind) or {}
        out[kind] = {"base_url": entry.get("base_url", "") or "",
                     "api_key_masked": mask_secret(entry.get("api_key", "")),
                     "model": entry.get("model", "") or ""}
    out["chat_provider"] = cfg.get("chat_provider", "doubao")
    for provider in ("doubao", "deepseek"):
        entry = cfg.get(provider) or {}
        out[provider] = {"model": entry.get("model", ""), "api_key_masked": mask_secret(entry.get("api_key", ""))}
    cap = cfg.get("capacity") or {}
    out["capacity"] = {field: cap.get(field, _CAPACITY_RANGES[field][2]) for field in _CAPACITY_RANGES}
    return out


def parse_config_input(data):
    """IFC-419: validate ProviderConfigIn; return only provided/changed fields.

    api_key present-but-empty means 'keep existing' (handled by the view); base_url
    may not be empty (https required). capacity out of ADR-409 bounds -> 400.
    """
    if not isinstance(data, dict):
        raise ApiError("INVALID_INPUT", "请求体须为对象")
    changes = {}
    if "chat_provider" in data:
        if data["chat_provider"] not in ("doubao", "deepseek"):
            raise ApiError("INVALID_PROVIDER", "请选择豆包或 DeepSeek")
        changes["chat_provider"] = data["chat_provider"]
    if "deepseek_api_key" in data:
        key = data["deepseek_api_key"]
        if not isinstance(key, str) or len(key) > 1024 or key != key.strip() or any(ord(c) < 32 for c in key):
            raise ApiError("INVALID_API_KEY", "DeepSeek API Key 格式不合法")
        changes["deepseek_api_key"] = key
    if any(name in data for name in ("chat_provider", "deepseek_api_key")) and (any(k in data for k in KINDS) or "hosts" in data):
        raise ApiError("INVALID_INPUT", "模型选择不能与旧版供应方字段混合提交")
    if "api_key" in data:
        from .conf import ark_presets
        key = data["api_key"]
        if not isinstance(key, str) or len(key) > 1024 or key != key.strip() or any(ord(c) < 32 for c in key):
            raise ApiError("INVALID_API_KEY", "API Key 格式不合法")
        if any(k in data for k in KINDS) or "hosts" in data:
            raise ApiError("INVALID_INPUT", "统一 Key 不能与旧版供应方字段混合提交")
        if key:
            changes.update({kind: {"base_url": preset["base_url"], "model": preset["model"], "api_key": key} for kind, preset in ark_presets().items()})
    if "hosts" in data:
        hosts = data["hosts"]
        if not isinstance(hosts, str) or len(hosts) > 4096:
            raise ApiError("INVALID_HOSTS", "白名单主机不合法")
        changes["hosts"] = hosts
    for kind in KINDS:
        if kind in data:
            block = data[kind]
            if not isinstance(block, dict):
                raise ApiError("INVALID_PROVIDER", kind + " 配置须为对象")
            entry = {}
            if "base_url" in block:
                entry["base_url"] = _validate_url(block["base_url"])
            if "api_key" in block:
                key = block["api_key"]
                if not isinstance(key, str) or len(key) > 1024:
                    raise ApiError("INVALID_API_KEY", "api_key 不合法")
                entry["api_key"] = key  # "" -> keep (view skips empty write)
            if "model" in block:
                model = block["model"]
                if not isinstance(model, str) or len(model) > 128:
                    raise ApiError("INVALID_MODEL", "model 过长")
                entry["model"] = model
            if entry:
                changes[kind] = entry
    if "capacity" in data:
        cap = data["capacity"]
        if not isinstance(cap, dict):
            raise ApiError("INVALID_CAPACITY", "容量配置须为对象")
        cap_changes = {}
        for field in _CAPACITY_RANGES:
            if field in cap:
                lo, hi, _ = _CAPACITY_RANGES[field]
                try:
                    value = int(cap[field])
                except (TypeError, ValueError):
                    raise ApiError("INVALID_CAPACITY", field + " 须为整数", 400) from None
                if not lo <= value <= hi:
                    raise ApiError("INVALID_CAPACITY", field + " 须在 " + str(lo) + "–" + str(hi) + " 之间", 400,
                                   {"field": field, "min": lo, "max": hi})
                cap_changes[field] = value
        if cap_changes:
            changes["capacity"] = cap_changes
    return changes
