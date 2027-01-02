"""审计写入（IFC-001）。同事务写入；detail 写入前脱敏。"""
from dataclasses import dataclass
from typing import Any, Literal

from .masking import PHONE_RE
from .models import AuditLog

AuditResult = Literal["SUCCESS", "FAILURE", "DENIED"]

AUDIT_ACTIONS = {
    "PRIVACY_ACCEPTED",
    "ADMIN_LOGIN", "ADMIN_LOGIN_FAILED", "REGISTER", "CERTIFY_BY_REGISTRY",
    "HEAD_ASSIGNED", "HEAD_SUCCEEDED", "APPEAL_SUBMITTED", "APPEAL_DECIDED",
    "APPEAL_WITHDRAWN", "RESIDENT_APPLICATION_WITHDRAWN",
    "RESIDENT_APPLICATION_DECIDED", "RESIDENT_REMOVED", "RESIDENT_LEFT",
    "RESIDENT_APPLICATION_CLOSED", "APPEAL_CLOSED",
    "CERTIFICATION_REVOKED", "ACCOUNT_CANCELLED", "ACCOUNTS_MERGED", "PHONE_CHANGED",
    "PHONE_BOUND", "EMAIL_OWNERSHIP_CHANGED", "REGISTRY_IMPORTED", "REGISTRY_UNIT_CHANGED",
    "SEAT_GRANTED", "SEAT_CHANGED", "SEAT_REVOKED", "SEAT_EXPIRED", "SEAT_INVALIDATED",
    "SEAT_BOUND", "SEAT_BIND_CONFLICT",
    "COMMITTEE_CONFIG_CHANGED", "APPROVAL_FLOW_CHANGED", "RESOLUTION_SUBMITTED",
    "RESOLUTION_WITHDRAWN", "RESOLUTION_DECIDED", "CLAIM_SUBMITTED", "CLAIM_WITHDRAWN",
    "CLAIM_DECIDED", "INCOME_SUBMITTED", "INCOME_WITHDRAWN", "INCOME_DECIDED",
    "INCOME_VOIDED", "INCOME_DELETED", "INCOME_IMPORTED", "POLL_CREATED", "POLL_CLOSED",
    "LEDGER_CATEGORY_CREATE", "LEDGER_CATEGORY_ENABLE", "LEDGER_CATEGORY_DISABLE",
    "LEDGER_CATEGORY_UP", "LEDGER_CATEGORY_DOWN",
    "REPORT_GENERATED", "ACCOUNT_CREATED", "ACCOUNT_UPDATED", "AUDIT_PURGED", "ADMIN_CREATED", "ADMIN_PASSWORD_RESET",
    "SYSTEM_CONFIG_CHANGED", "MERGE_ANSWER_DISCARDED", "POLL_VOTED",
    "CONTENT_POST_PUBLISHED", "CONTENT_POST_UPDATED", "CONTENT_POST_OFFLINED", "CONTENT_CATEGORIES_UPDATED",
    "CONTENT_POST_DELETED", "CONTENT_SERVICE_CONFIG_CHANGED", "CONTENT_SERVICE_TESTED",
    "CONTENT_VIDEO_REQUESTED", "CONTENT_VIDEO_COMPLETED", "CONTENT_MEDIA_DELETED",
    "CONTENT_PLATFORM_ACCOUNT_CHANGED", "CONTENT_DRAFT_PUSHED", "CONTENT_PACK_EXPORTED",
    "CONTENT_PLATFORM_AUTH_EXPIRED",
    "HISTORICAL_EXPENSE_IMPORTED", "HISTORICAL_EXPENSE_VOIDED",
    "HISTORICAL_EXPENSE_SUBMITTED", "HISTORICAL_EXPENSE_REJECTED", "HISTORICAL_EXPENSE_WITHDRAWN",
    "CYBER_FOLDER_CREATED", "CYBER_FOLDER_RENAMED", "CYBER_FOLDER_MOVED", "CYBER_FOLDER_DELETED",
    "CYBER_DOCUMENT_UPLOADED", "CYBER_DOCUMENT_UPDATED", "CYBER_DOCUMENT_RENAMED",
    "CYBER_DOCUMENT_MOVED", "CYBER_DOCUMENT_DELETED",
    "CYBER_DOCUMENT_PAUSE", "CYBER_DOCUMENT_RESUME", "CYBER_DOCUMENT_COPY",
    "CYBER_DOCUMENT_TRASH", "CYBER_DOCUMENT_RESTORE", "CYBER_DOCUMENT_PURGE",
    "CYBER_LAB_ACTION", "CYBER_DOCUMENT_LINKS", "CYBER_DOCUMENT_SLICING", "CYBER_DOCUMENT_REVIEWED",
    "CYBER_DOCUMENT_ROLLBACK", "CYBER_DOCUMENT_RETRY", "CYBER_DOCUMENT_CANCEL",
}

SENSITIVE_KEYS = {"password", "code", "token", "session_key", "secret", "authorization"}


@dataclass(frozen=True)
class AuditActor:
    type: str
    id: int | None = None
    label: str = ""


def _scrub(value: Any, depth: int = 0) -> Any:
    if depth > 6:
        return "***"
    if isinstance(value, dict):
        result = {}
        for k, v in value.items():
            if str(k).lower() in SENSITIVE_KEYS:
                result[k] = "***"
            else:
                result[k] = _scrub(v, depth + 1)
        return result
    if isinstance(value, (list, tuple)):
        return [_scrub(v, depth + 1) for v in value]
    if isinstance(value, str):
        if PHONE_RE.match(value):
            return value[:3] + "****" + value[-4:]
        return value
    return value


class AuditService:
    @staticmethod
    def record(*, actor: AuditActor, action: str, object_type: str, object_id: str,
               result: AuditResult, detail: dict | None = None, ip: str | None = None) -> None:
        if action not in AUDIT_ACTIONS:
            raise ValueError(f"未登记的审计动作: {action}")
        AuditLog.objects.create(
            actor_type=actor.type,
            actor_id=actor.id,
            actor_label=actor.label[:64],
            action=action,
            object_type=object_type,
            object_id=str(object_id)[:64],
            result=result,
            detail=_scrub(detail or {}),
            ip=ip,
        )


def system_actor() -> AuditActor:
    return AuditActor(type="SYSTEM", id=None, label="系统")
