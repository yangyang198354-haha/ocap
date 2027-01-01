"""MOD-466 / IFC-483: knowledge-base folder tree and document organization service.

[DEVIATION: IFC-483] Write functions take a keyword-only ``admin`` actor so the
same-transaction audit entry (IFC-484) records the real operator.
"""
from typing import TYPE_CHECKING, Final

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError

from apps.core.audit import AuditActor, AuditService
from apps.core.errors import ApiError, NotFound
from .models import CyberDocument, CyberFolder

if TYPE_CHECKING:
    from apps.accounts.models import AdminAccount

_UNSET: Final = object()
FOLDER_NAME_MESSAGE = "文件夹名称须为1–200个非空字符"
FOLDER_CONFLICT_MESSAGE = "同一位置已存在同名文件夹"
FOLDER_NOT_EMPTY_MESSAGE = "文件夹非空，请先移走或删除其中内容"
FOLDER_CYCLE_MESSAGE = "不能移动到自身或其子文件夹"
VERSION_CONFLICT_MESSAGE = "版本已变化，请刷新后重试"


def validate_folder_name(raw: object) -> str:
    if not isinstance(raw, str):
        raise ApiError("FOLDER_INVALID", FOLDER_NAME_MESSAGE)
    name = raw.strip()
    if not 1 <= len(name) <= 200:
        raise ApiError("FOLDER_INVALID", FOLDER_NAME_MESSAGE)
    return name


def parse_folder_id(raw: object, *, allow_root_token: bool = False) -> int | None:
    if raw is None:
        return None
    if allow_root_token and isinstance(raw, str) and raw.strip().lower() == "root":
        return None
    if isinstance(raw, bool):
        raise ApiError("FOLDER_INVALID", "文件夹参数不合法")
    if isinstance(raw, int):
        if raw > 0:
            return raw
        raise ApiError("FOLDER_INVALID", "文件夹参数不合法")
    if isinstance(raw, str):
        value = raw.strip()
        if value.isdigit():
            number = int(value)
            if number > 0:
                return number
        raise ApiError("FOLDER_INVALID", "文件夹参数不合法")
    raise ApiError("FOLDER_INVALID", "文件夹参数不合法")


def parse_expected_version(raw: object) -> int:
    if isinstance(raw, bool) or raw is None:
        raise ApiError("VERSION_REQUIRED", "请提供预期版本")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip().isdigit():
        return int(raw.strip())
    raise ApiError("VERSION_REQUIRED", "请提供预期版本")


def require_folder(folder_id: int) -> CyberFolder:
    folder = CyberFolder.objects.filter(pk=folder_id).first()
    if folder is None:
        raise ApiError("FOLDER_NOT_FOUND", "目标文件夹不存在", 404)
    return folder


def check_scope(folder, kind):
    if folder and folder.scope and folder.scope != kind:
        raise ApiError("INVALID_SCOPE", "目录与目标知识库不匹配")


def _sibling_exists(name: str, parent_id: int | None, exclude_id: int | None = None) -> bool:
    rows = CyberFolder.objects.filter(name=name)
    rows = rows.filter(parent_id__isnull=True) if parent_id is None else rows.filter(parent_id=parent_id)
    if exclude_id is not None:
        rows = rows.exclude(pk=exclude_id)
    return rows.exists()


def is_descendant(folder_id: int, candidate_parent_id: int | None) -> bool:
    seen: set[int] = set()
    current = candidate_parent_id
    while current is not None and current not in seen:
        if current == folder_id:
            return True
        seen.add(current)
        current = CyberFolder.objects.filter(pk=current).values_list("parent_id", flat=True).first()
    return False


def record_kb_audit(admin: "AdminAccount", action: str, object_type: str, object_id: int,
                    detail: dict[str, object]) -> None:
    if admin is None:
        raise ValueError("知识库操作审计缺少操作人")
    AuditService.record(
        actor=AuditActor(type="ADMIN", id=admin.pk, label=admin.username),
        action=action,
        object_type=object_type,
        object_id=str(object_id),
        result="SUCCESS",
        detail=detail,
    )


def folder_payload(folder: CyberFolder) -> dict[str, object]:
    return {"id": folder.pk, "name": folder.name, "parent_id": folder.parent_id, "version": folder.version}


def create_folder(name: object, parent_id: object = None, *, admin: "AdminAccount", scope: str = "") -> CyberFolder:
    clean_name = validate_folder_name(name)
    clean_parent_id = parse_folder_id(parent_id)
    with transaction.atomic():
        from .jobs import capacity_lock
        capacity_lock()
        parent = require_folder(clean_parent_id) if clean_parent_id is not None else None
        if scope not in ("", "GENERAL", "CASE", "LAW"):
            raise ApiError("INVALID_SCOPE", "知识库分类不合法")
        if parent and parent.scope:
            check_scope(parent, scope or parent.scope)
            scope = parent.scope
        if _sibling_exists(clean_name, clean_parent_id):
            raise ApiError("FOLDER_NAME_CONFLICT", FOLDER_CONFLICT_MESSAGE, 409)
        try:
            folder = CyberFolder.objects.create(name=clean_name, parent=parent, scope=scope)
        except IntegrityError:
            raise ApiError("FOLDER_NAME_CONFLICT", FOLDER_CONFLICT_MESSAGE, 409) from None
        record_kb_audit(admin, "CYBER_FOLDER_CREATED", "cyber_folder", folder.pk,
                        {"name": folder.name, "parent_id": folder.parent_id})
    return folder


def update_folder(folder_id: int, *, expected_version: object, admin: "AdminAccount",
                  name: object = _UNSET, parent_id: object = _UNSET) -> CyberFolder:
    if name is _UNSET and parent_id is _UNSET:
        raise ApiError("FOLDER_INVALID", "请提供要修改的名称或位置")
    version = parse_expected_version(expected_version)
    new_name: str | None = validate_folder_name(name) if name is not _UNSET else None
    new_parent_id: int | None = None
    if parent_id is not _UNSET:
        new_parent_id = parse_folder_id(parent_id)
    with transaction.atomic():
        from .jobs import capacity_lock
        capacity_lock()
        folder = CyberFolder.objects.select_for_update().filter(pk=folder_id).first()
        if folder is None:
            raise ApiError("FOLDER_NOT_FOUND", "目标文件夹不存在", 404)
        if folder.version != version:
            raise ApiError("REVISION_CONFLICT", VERSION_CONFLICT_MESSAGE, 409)
        old_name, old_parent_id = folder.name, folder.parent_id
        target_name = new_name if new_name is not None else folder.name
        target_parent_id = new_parent_id if parent_id is not _UNSET else folder.parent_id
        if parent_id is not _UNSET and target_parent_id is not None:
            if target_parent_id == folder.pk:
                raise ApiError("FOLDER_CYCLE", FOLDER_CYCLE_MESSAGE)
            check_scope(require_folder(target_parent_id), folder.scope)
            if is_descendant(folder.pk, target_parent_id):
                raise ApiError("FOLDER_CYCLE", FOLDER_CYCLE_MESSAGE)
        if _sibling_exists(target_name, target_parent_id, exclude_id=folder.pk):
            raise ApiError("FOLDER_NAME_CONFLICT", FOLDER_CONFLICT_MESSAGE, 409)
        folder.name = target_name
        folder.parent_id = target_parent_id
        folder.version = folder.version + 1
        try:
            folder.save(update_fields=["name", "parent", "version", "updated_at"])
        except IntegrityError:
            raise ApiError("FOLDER_NAME_CONFLICT", FOLDER_CONFLICT_MESSAGE, 409) from None
        if target_name != old_name:
            record_kb_audit(admin, "CYBER_FOLDER_RENAMED", "cyber_folder", folder.pk,
                            {"name": target_name, "old_name": old_name, "parent_id": folder.parent_id})
        if target_parent_id != old_parent_id:
            record_kb_audit(admin, "CYBER_FOLDER_MOVED", "cyber_folder", folder.pk,
                            {"name": target_name, "from_parent_id": old_parent_id, "to_parent_id": target_parent_id})
    return folder


def delete_folder(folder_id: int, *, expected_version: object, admin: "AdminAccount") -> None:
    version = parse_expected_version(expected_version)
    with transaction.atomic():
        from .jobs import capacity_lock
        capacity_lock()
        folder = CyberFolder.objects.select_for_update().filter(pk=folder_id).first()
        if folder is None:
            raise ApiError("FOLDER_NOT_FOUND", "目标文件夹不存在", 404)
        if folder.version != version:
            raise ApiError("REVISION_CONFLICT", VERSION_CONFLICT_MESSAGE, 409)
        snapshot = {"name": folder.name, "parent_id": folder.parent_id}
        if folder.children.exists() or folder.documents.exists():
            raise ApiError("FOLDER_NOT_EMPTY", FOLDER_NOT_EMPTY_MESSAGE, 409)
        try:
            folder.delete()
        except ProtectedError:
            raise ApiError("FOLDER_NOT_EMPTY", FOLDER_NOT_EMPTY_MESSAGE, 409) from None
        record_kb_audit(admin, "CYBER_FOLDER_DELETED", "cyber_folder", folder_id, snapshot)


def folder_tree() -> dict[str, object]:
    folders = list(CyberFolder.objects.order_by("name", "id").values("id", "name", "parent_id", "version"))
    counts = {
        row["folder_id"]: row["total"]
        for row in CyberDocument.objects.exclude(state__in=("DELETED", "TRASHED")).filter(folder__isnull=False)
        .values("folder_id").annotate(total=Count("pk"))
    }
    root_count = CyberDocument.objects.exclude(state__in=("DELETED", "TRASHED")).filter(folder__isnull=True).count()
    nodes = {
        row["id"]: {**row, "document_count": counts.get(row["id"], 0), "children": []}
        for row in folders
    }
    roots: list[dict[str, object]] = []
    for row in folders:
        node = nodes[row["id"]]
        parent_id = row["parent_id"]
        if parent_id is not None and parent_id in nodes:
            nodes[parent_id]["children"].append(node)
        else:
            roots.append(node)
    return {"folders": roots, "root_document_count": root_count}


def resolve_folder_ref(raw: object) -> int | None:
    if raw is None:
        return None
    if isinstance(raw, str) and raw.strip() in ("", "root"):
        return None
    folder_id = parse_folder_id(raw)
    require_folder(folder_id)
    return folder_id


def _validate_document_title(raw: object) -> str:
    if not isinstance(raw, str):
        raise ApiError("DOCUMENT_INVALID", "标题不合法，须为1–200个非空字符")
    title = raw.strip()
    if not 1 <= len(title) <= 200:
        raise ApiError("DOCUMENT_INVALID", "标题不合法，须为1–200个非空字符")
    return title


def rename_document(document_id: int, title: object, expected_version: object, *,
                    admin: "AdminAccount") -> CyberDocument:
    version = parse_expected_version(expected_version)
    new_title = _validate_document_title(title)
    with transaction.atomic():
        from .jobs import capacity_lock
        capacity_lock()
        document = CyberDocument.objects.select_for_update().filter(pk=document_id).first()
        if document is None:
            raise NotFound()
        if document.state in ("DELETED", "TRASHED", "DELETE_PENDING") or document.version != version:
            raise ApiError("REVISION_CONFLICT", VERSION_CONFLICT_MESSAGE, 409)
        old_title = document.title
        document.title = new_title
        document.version = document.version + 1
        document.save(update_fields=["title", "version", "updated_at"])
        record_kb_audit(admin, "CYBER_DOCUMENT_RENAMED", "cyber_document", document.pk,
                        {"title": new_title, "old_title": old_title, "folder_id": document.folder_id})
    return document


def move_document(document_id: int, folder_id: object, expected_version: object, *,
                  admin: "AdminAccount") -> CyberDocument:
    version = parse_expected_version(expected_version)
    target_folder_id = parse_folder_id(folder_id)
    with transaction.atomic():
        from .jobs import capacity_lock
        capacity_lock()
        document = CyberDocument.objects.select_for_update().filter(pk=document_id).first()
        if document is None:
            raise NotFound()
        if document.state in ("DELETED", "TRASHED", "DELETE_PENDING") or document.version != version:
            raise ApiError("REVISION_CONFLICT", VERSION_CONFLICT_MESSAGE, 409)
        if target_folder_id is not None:
            check_scope(require_folder(target_folder_id), document.kind)
        old_folder_id = document.folder_id
        document.folder_id = target_folder_id
        document.version = document.version + 1
        document.save(update_fields=["folder", "version", "updated_at"])
        record_kb_audit(admin, "CYBER_DOCUMENT_MOVED", "cyber_document", document.pk,
                        {"title": document.title, "from_folder_id": old_folder_id,
                         "to_folder_id": target_folder_id})
    return document
