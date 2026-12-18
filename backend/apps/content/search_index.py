"""信息公开文章的赛博检索索引：正文文本 + 图片 OCR 文本。"""
import hashlib
from pathlib import Path
import re
import time

from django.conf import settings
from django.db import transaction

from .models import ContentPost, ContentPostSearch, MediaItem, MediaText
from .richtext import extract_media_ids, render_text

MAX_OCR_CHARS_PER_IMAGE = 20000
MAX_INDEX_OCR_CHARS = 100000
MIN_BODY_CHARS = 50
IMAGE_HEAVY_BODY_CHARS = 100
NO_TEXT_CHARS = 10

_OCR_EXTS = {"image/jpeg", "image/png"}
_LOCAL_CODES = {
    "LOCAL_BUSY", "LOCAL_TIMEOUT", "LOCAL_MODEL_MISSING", "LOCAL_EMPTY_TEXT",
    "LOCAL_RESOURCE_LIMIT", "LOCAL_UNAVAILABLE", "LOCAL_INFERENCE_FAILED",
}
_RETRY_CODES = {
    "LOCAL_BUSY", "LOCAL_TIMEOUT", "LOCAL_UNAVAILABLE",
    "PROVIDER_TIMEOUT", "PROVIDER_READ_TIMEOUT", "PROVIDER_CONNECT_TIMEOUT",
    "PROVIDER_UNAVAILABLE",
}


def ocr_image(path: Path, mime: str, sha256: str) -> str:
    """对图片文件执行 OCR；单独封装便于测试替换外部模型边界。"""
    from apps.cyber import providers

    if mime not in _OCR_EXTS:
        raise ValueError("UNSUPPORTED_IMAGE")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("MEDIA_CHANGED")
    return providers.ocr(data, mime)


def _chars(text: str) -> int:
    return len(re.sub(r"\s", "", text or ""))


def _ocr_error_code(error: Exception) -> str:
    code = str(error)
    if code in _LOCAL_CODES or code in {"MEDIA_CHANGED", "UNSUPPORTED_IMAGE"}:
        return code[:32]
    try:
        from apps.cyber.providers import PROVIDER_CODES
        if code in PROVIDER_CODES:
            return code[:32]
    except Exception:  # noqa: BLE001 - 诊断码回退不能影响索引流程
        pass
    return "OCR_FAILED"


class SearchIndexService:
    @staticmethod
    def image_rows(doc: dict) -> list[MediaItem]:
        ids = extract_media_ids(doc)
        if not ids:
            return []
        rows = MediaItem.objects.filter(media_type="IMAGE", state="SAVED").in_bulk(ids)
        return [rows[key] for key in ids if key in rows]

    @staticmethod
    def ocr_media(media: MediaItem, *, retry_failed: bool = False) -> MediaText | None:
        if media.media_type != "IMAGE":
            return None
        cached = MediaText.objects.filter(media=media).first()
        if cached and media.sha256 and cached.sha256 == media.sha256:
            if cached.state in ("READY", "EMPTY") or not retry_failed:
                return cached
        root = Path(settings.MEDIA_ROOT).resolve()
        path = (root / media.storage_path).resolve()
        text, state, error = "", "EMPTY", ""
        if not path.is_relative_to(root) or not path.is_file():
            state, error = "FAILED", "MEDIA_MISSING"
        else:
            for attempt in range(3):
                try:
                    text = (ocr_image(path, media.content_type, media.sha256) or "").strip()[:MAX_OCR_CHARS_PER_IMAGE]
                    state = "READY" if text else "EMPTY"
                    break
                except Exception as exc:  # noqa: BLE001 - 外部 OCR 边界统一转为失败状态
                    code = _ocr_error_code(exc)
                    if code == "LOCAL_EMPTY_TEXT":
                        text, state, error = "", "EMPTY", ""
                        break
                    if code in _RETRY_CODES and attempt < 2:
                        time.sleep(0.4 * (attempt + 1))
                        continue
                    state, error = "FAILED", code
                    break
        row, _ = MediaText.objects.update_or_create(
            media=media,
            defaults={"sha256": media.sha256, "text": text, "state": state, "error_code": error},
        )
        return row

    @staticmethod
    def _collect(doc: dict) -> tuple[str, list[MediaItem], dict]:
        body = render_text(doc, include_placeholders=False).strip()
        images = SearchIndexService.image_rows(doc)
        texts = MediaText.objects.filter(media_id__in=[item.id for item in images])
        return body, images, {row.media_id: row for row in texts}

    @staticmethod
    def _snapshot(post: ContentPost, doc: dict | None = None) -> dict:
        doc = post.doc if doc is None else doc
        body, images, by_media = SearchIndexService._collect(doc)
        ocr_parts: list[str] = []
        ready = pending = failed = 0
        for media in images:
            row = by_media.get(media.id)
            if row is None or row.sha256 != media.sha256 or (not media.sha256 and row.state != "FAILED"):
                pending += 1
            elif row.state == "FAILED":
                failed += 1
            else:
                ready += 1
                if row.text.strip():
                    ocr_parts.append(row.text.strip())
        ocr_text = "\n".join(ocr_parts)[:MAX_INDEX_OCR_CHARS]
        if not images:
            state = "NO_IMAGES"
        elif pending:
            state = "PENDING"
        elif failed == len(images):
            state = "FAILED"
        elif failed:
            state = "PARTIAL"
        else:
            state = "COMPLETE"
        return {
            "body_text": body, "ocr_text": ocr_text, "image_count": len(images),
            "ocr_ready": ready, "ocr_pending": pending, "ocr_failed": failed, "ocr_state": state,
        }

    @staticmethod
    def sync(post: ContentPost) -> ContentPostSearch:
        index, _ = ContentPostSearch.objects.update_or_create(
            post=post, defaults=SearchIndexService._snapshot(post),
        )
        return index

    @staticmethod
    @transaction.atomic
    def schedule(post: ContentPost, *, admin_id: int, admin_label: str, include_drafts: bool = False) -> bool:
        post = ContentPost.objects.select_for_update().get(pk=post.pk)
        if post.status != "PUBLISHED" and not (include_drafts and post.status == "DRAFT"):
            return False
        index = SearchIndexService.sync(post)
        if index.ocr_pending <= 0 and index.ocr_failed <= 0:
            return False
        from .jobs import JobService
        from .models import ContentJob

        # 排队中的任务读取最新文章。运行中的任务仅在版本未变时可复用。
        version = post.updated_at.isoformat()
        active = ContentJob.objects.filter(
            kind="POST_INDEX", subject_type="content_post", subject_id=str(post.id),
            status__in=("QUEUED", "WAITING_REMOTE", "RUNNING"),
        ).values_list("status", "payload")
        draft = post.status == "DRAFT"
        if any(bool(payload.get("draft")) == draft and
               (status != "RUNNING" or payload.get("version") == version) for status, payload in active):
            return False
        JobService.enqueue(
            kind="POST_INDEX", payload={"post_id": post.id, "version": version, "draft": draft},
            admin_id=admin_id, admin_label=admin_label,
            subject_type="content_post", subject_id=str(post.id), max_attempts=2,
        )
        return True

    @staticmethod
    def index_post(post_id: int, *, draft: bool = False) -> dict:
        rows = ContentPost.objects.filter(pk=post_id, status="DRAFT" if draft else "PUBLISHED")
        post = rows.first()
        if post is None:
            return {"post_id": post_id, "state": "SKIPPED"}
        images = SearchIndexService.image_rows(post.doc)
        for media in images:
            SearchIndexService.ocr_media(media, retry_failed=True)
        # OCR 时不持锁。任务结束后以当前版本重建，避免旧任务覆盖新正文。
        with transaction.atomic():
            post = rows.select_for_update().first()
            if post is None:
                return {"post_id": post_id, "state": "SKIPPED"}
            index = SearchIndexService.sync(post)
        return {
            "post_id": post.id, "state": index.ocr_state,
            "image_count": index.image_count, "ocr_ready": index.ocr_ready,
            "ocr_pending": index.ocr_pending, "ocr_failed": index.ocr_failed,
        }

    @staticmethod
    def searchability(post: ContentPost, doc: dict | None = None) -> dict:
        """编辑页/列表用的可检索性快照；不写库，允许传入尚未保存的正文。"""
        snapshot = SearchIndexService._snapshot(post, doc)
        body_chars = _chars(snapshot.pop("body_text"))
        ocr_chars = _chars(snapshot.pop("ocr_text"))
        reasons: list[str] = []
        if body_chars < MIN_BODY_CHARS:
            reasons.append("BODY_TEXT_LOW")
        if snapshot["image_count"] and body_chars < IMAGE_HEAVY_BODY_CHARS and ocr_chars < IMAGE_HEAVY_BODY_CHARS:
            reasons.append("IMAGE_HEAVY")
        if snapshot["ocr_pending"]:
            reasons.append("OCR_PENDING")
        if snapshot["ocr_failed"]:
            reasons.append("OCR_FAILED")
        if body_chars + ocr_chars < NO_TEXT_CHARS:
            reasons.append("NO_SEARCHABLE_TEXT")
        return {
            "state": snapshot.pop("ocr_state"), "body_chars": body_chars, "ocr_chars": ocr_chars,
            **snapshot, "reasons": reasons,
        }
