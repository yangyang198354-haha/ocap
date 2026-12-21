"""导入预检不写入业务表，提交时再次检查文件、账户和逐行校验结果。"""
import hashlib
import json
from decimal import Decimal

from .errors import ApiError
from .money import money


def preview_key(raw, account, errors, mapping=None):
    digest = hashlib.sha256(raw)
    digest.update(json.dumps([account.pk, errors], sort_keys=True).encode())
    if mapping:
        digest.update(json.dumps(mapping, sort_keys=True).encode())
    return digest.hexdigest()


def verify_preview(expected, raw, account, errors, mapping=None):
    if expected != preview_key(raw, account, errors, mapping):
        raise ApiError("PREVIEW_CHANGED", "文件、账户或重复记录已变化，请重新预检", 409)


def import_preview(raw, account, records, errors, mapping=None):
    duplicates = sum(error["reason"] == "DUPLICATE" for error in errors)
    return {
        "unmatched": list(dict.fromkeys(e["category"] for e in errors if e["reason"] == "CATEGORY")),
        "preview_id": preview_key(raw, account, errors, mapping),
        "total_amount": money(sum((r["amount"] for r in records), Decimal("0.00"))),
        "valid_count": len(records), "duplicate_count": duplicates,
        "error_count": len(errors) - duplicates, "errors": errors[:100],
        "records": [{**r, "amount": money(r["amount"])} for r in records[:100]],
    }
