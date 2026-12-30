"""MOD-045：信息公开内容服务（IFC-175）。"""
import hashlib
import logging
import uuid
from datetime import date
from typing import Mapping

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.core.audit import AuditActor, AuditService
from apps.core.errors import ApiError, NotFound

from .conf import ContentSettings
from .covers import normalize_crop, sign_cover_url
from .media import sign_media_url
from .models import ContentPost, ContentPostMedia, MediaItem
from .richtext import (
    DocValidationError, extract_media_ids, render_html, render_pages, render_text, validate_doc_ex,
)
from .styles import StyleService
from .search_index import SearchIndexService

logger = logging.getLogger(__name__)

# "新建内容"的默认占位标题；发布时视为标题缺失（AC-105-03，ADR-063 第 9 条）。前端从同一值创建
UNTITLED_PLACEHOLDER = "未命名内容"


def _actor(admin) -> AuditActor:
    return AuditActor("ADMIN", getattr(admin, "id", None),
                      getattr(admin, "username", "") or getattr(admin, "label", ""))


def _validate_style_key(style_key: str) -> str:
    if style_key in {"builtin:classic", "builtin:notice", "builtin:formal"}:
        return style_key
    if style_key.startswith("custom:"):
        from .models import StyleTemplate
        try:
            StyleTemplate.objects.get(id=int(style_key.split(":", 1)[1]))
            return style_key
        except (ValueError, StyleTemplate.DoesNotExist):
            pass
    raise ApiError("STYLE_INVALID", "样式模板不存在", 400, {"field": "style_key"})


def _validate_doc(doc):
    """宽容模式（ADR-062）：返回 ValidationResult；结构/限额错误仍 400，并带 block_index/block_type。"""
    try:
        return validate_doc_ex(doc, max_bytes=int(ContentSettings.get("content.post.max_doc_bytes")))
    except DocValidationError as exc:
        details = {"path": exc.path, "reason": exc.reason,
                   "block_index": exc.block_index, "block_type": exc.block_type}
        raise ApiError("CONTENT_INVALID_DOC", "正文格式不合法", 400, details) from exc


def _resolver(ttl: int | None = None):
    def resolve(media_id):
        row = MediaItem.objects.filter(id=media_id).first()
        if row is None:
            return None
        return {"url": sign_media_url(row.id, ttl_seconds=ttl, absolute=True),
                "media_type": row.media_type, "title": row.title}
    return resolve


def _validate_publishable(title, doc):
    missing = []
    if not title.strip() or title.strip() == UNTITLED_PLACEHOLDER:
        missing.append("title")
    ids = extract_media_ids(doc)
    if not render_text(doc).strip() and not ids:
        missing.append("body")
    if missing:
        raise ApiError("POST_INCOMPLETE", "内容不完整", 400, {"missing": missing})
    found = set(MediaItem.objects.filter(id__in=ids).values_list("id", flat=True)) if ids else set()
    if len(found) != len(ids):
        raise ApiError("POST_MEDIA_MISSING", "引用的素材不存在", 400)


class PostService:
    @staticmethod
    def validate_publication(value):
        if not isinstance(value, dict):
            raise ApiError("INVALID_VALUE", "发布信息格式不合法", 400)
        result = {}
        for key, limit in (("author", 64),):
            text = value.get(key, "")
            if not isinstance(text, str) or len(text.strip()) > limit:
                raise ApiError("INVALID_VALUE", "作者过长或格式不合法", 400)
            result[key] = text.strip()
        result["location"] = ""  # 城市仅在发布时由服务端按接入 IP 判定。
        cover = value.get("cover_media_id") or ""
        if cover:
            try:
                cover = str(uuid.UUID(str(cover)))
            except (ValueError, TypeError, AttributeError):
                raise ApiError("INVALID_VALUE", "封面素材不合法", 400)
            if not MediaItem.objects.filter(id=cover, media_type="IMAGE").exists():
                raise ApiError("INVALID_VALUE", "请选择存在的图片作为封面", 400)
        result["cover_media_id"] = cover
        category = value.get("category", "")
        if not isinstance(category, str) or len(category.strip()) > 16:
            raise ApiError("INVALID_VALUE", "文章分类不合法", 400)
        if category.strip():
            result["category"] = category.strip()
        tags = value.get("tags", [])
        if tags is None:
            tags = []
        if not isinstance(tags, list):
            raise ApiError("INVALID_VALUE", "标签格式不合法", 400)
        clean_tags: list[str] = []
        for raw_tag in tags:
            if not isinstance(raw_tag, str):
                raise ApiError("INVALID_VALUE", "标签格式不合法", 400)
            tag = raw_tag.strip().lstrip("#").strip()
            if not tag:
                continue
            if len(tag) > 20:
                raise ApiError("INVALID_VALUE", "单个标签不能超过 20 个字", 400)
            if tag not in clean_tags:
                clean_tags.append(tag)
        if len(clean_tags) > 10:
            raise ApiError("INVALID_VALUE", "最多设置 10 个标签", 400)
        result["tags"] = clean_tags
        if value.get("pin_until"):
            try:
                result["pin_until"] = date.fromisoformat(value["pin_until"]).isoformat()
            except (ValueError, TypeError):
                raise ApiError("INVALID_VALUE", "置顶截止日期不合法", 400) from None
        if not isinstance(value.get("featured", False), bool):
            raise ApiError("INVALID_VALUE", "精选设置不合法", 400)
        if value.get("featured"):
            result["featured"] = True
        crop = value.get("cover_crop")
        if crop is not None and cover:
            result["cover_crop"] = normalize_crop(crop)
        return result

    @staticmethod
    def publication_out(post):
        data = dict(post.publication)
        data["author"] = data.get("author") or post.created_by_label
        cover = data.get("cover_media_id")
        data["cover_url"] = sign_media_url(cover) if cover else ""
        data["cover_thumbnail_url"] = sign_cover_url(cover, data.get("cover_crop")) if cover else ""
        return data

    @staticmethod
    def create(*, title: str, doc: Mapping, style_key: str, admin, publication=None):
        """返回 (post, warnings, warning_total)（IFC-175 1.1.0）。"""
        result = _validate_doc(doc)
        clean_doc = result.doc
        key = _validate_style_key(style_key or "builtin:classic")
        clean_title = str(title or "").strip()
        if len(clean_title) > 200:
            raise ApiError("INVALID_VALUE", "标题过长", 400)
        post = ContentPost.objects.create(
            publication=PostService.validate_publication(publication if publication is not None else {}),
            title=clean_title, doc=clean_doc, style_key=key, status="DRAFT",
            created_by_admin_id=getattr(admin, "id", 0),
            created_by_label=getattr(admin, "username", "")[:64],
            updated_by_admin_id=getattr(admin, "id", 0),
        )
        PostService._sync_media(post)
        return post, list(result.warnings), result.warning_total

    @staticmethod
    def editable(post: ContentPost) -> dict:
        return {"publication": post.publication, **(post.revision or {
            "title": post.title, "doc": post.doc, "style_key": post.style_key})}

    @staticmethod
    @transaction.atomic
    def update(post_id: int, *, title=None, doc=None, style_key=None, publication=None, admin, expected_updated_at=None):
        """返回 (post, warnings, warning_total)（IFC-175 1.1.0）。"""
        post = PostService.get(post_id, lock=True)
        PostService.check_version(post.updated_at, expected_updated_at)
        previous = PostService.editable(post)
        editable = dict(previous)
        warnings: list = []
        warning_total = 0
        if title is not None:
            clean_title = str(title).strip()
            if len(clean_title) > 200:
                raise ApiError("INVALID_VALUE", "标题过长", 400)
            editable["title"] = clean_title
        if doc is not None:
            result = _validate_doc(doc)
            editable["doc"] = result.doc
            warnings, warning_total = list(result.warnings), result.warning_total
        if style_key is not None:
            editable["style_key"] = _validate_style_key(style_key)
        if publication is not None:
            editable["publication"] = PostService.validate_publication(publication)
            editable["publication"]["location"] = previous["publication"].get("location", "")
        if title is None and doc is None and style_key is None and publication is None:
            raise ApiError("INVALID_VALUE", "至少需要修改一项", 400)
        if editable == previous:
            return post, warnings, warning_total
        if post.status == "PUBLISHED" or post.revision:
            live = {"title": post.title, "doc": post.doc, "style_key": post.style_key, "publication": post.publication}
            post.revision = editable if editable != live else None
        else:
            post.title, post.doc, post.style_key = editable["title"], editable["doc"], editable["style_key"]
            post.publication = editable["publication"]
        post.updated_by_admin_id = getattr(admin, "id", 0)
        post.save()
        PostService._sync_media(post)
        return post, warnings, warning_total

    @staticmethod
    def _sync_media(post: ContentPost) -> None:
        ids = extract_media_ids(post.doc)
        if post.revision:
            ids = set(ids) | set(extract_media_ids(post.revision["doc"]))
        ids = set(ids)
        for publication in (post.publication, (post.revision or {}).get("publication", {})):
            if publication.get("cover_media_id"):
                ids.add(uuid.UUID(publication["cover_media_id"]))
        existing = set(MediaItem.objects.filter(id__in=ids).values_list("id", flat=True)) if ids else set()
        ContentPostMedia.objects.filter(post=post).exclude(media_id__in=existing).delete()
        for media_id in existing:
            ContentPostMedia.objects.get_or_create(post=post, media_id=media_id)
            MediaItem.objects.filter(id=media_id, state="CANDIDATE").update(state="SAVED")

    @staticmethod
    def _schedule_index(post, admin):
        try:
            SearchIndexService.schedule(post, admin_id=admin.id, admin_label=admin.username)
        except Exception:
            logger.exception("content search index schedule failed post=%s", post.pk)

    @staticmethod
    @transaction.atomic
    def publish(post_id: int, admin, *, expected_updated_at=None, location=None) -> ContentPost:
        post = PostService.get(post_id, lock=True)
        PostService.check_version(post.updated_at, expected_updated_at)
        editable = PostService.editable(post)
        is_update = post.status == "PUBLISHED"
        post.title, post.doc, post.style_key = editable["title"], editable["doc"], editable["style_key"]
        previous_location = post.publication.get("location", "")
        post.publication = PostService.validate_publication(editable["publication"])
        post.publication["location"] = previous_location
        _validate_publishable(post.title, post.doc)
        if is_update and not post.revision:
            PostService._schedule_index(post, admin)
            return post
        post.publication["location"] = location or "未知"
        post.style_key = _validate_style_key(post.style_key)
        post.revision = None
        post.status = "PUBLISHED"
        post.published_at = timezone.now()
        post.updated_by_admin_id = getattr(admin, "id", 0)
        post.save()
        PostService._sync_media(post)
        PostService._schedule_index(post, admin)
        AuditService.record(actor=_actor(admin), action="CONTENT_POST_UPDATED" if is_update else "CONTENT_POST_PUBLISHED",
                            object_type="content_post", object_id=str(post.id),
                            result="SUCCESS", detail={"title": post.title})
        return post

    @staticmethod
    @transaction.atomic
    def offline(post_id: int, admin) -> ContentPost:
        post = PostService.get(post_id, lock=True)
        if post.status != "PUBLISHED":
            raise ApiError("POST_STATE_INVALID", "仅已发布内容可下线", 409)
        post.status = "OFFLINE"
        post.save(update_fields=["status", "updated_at"])
        AuditService.record(actor=_actor(admin), action="CONTENT_POST_OFFLINED",
                            object_type="content_post", object_id=str(post.id),
                            result="SUCCESS", detail={"title": post.title})
        return post

    @staticmethod
    def delete(post_id: int, admin) -> None:
        post = PostService.get(post_id)
        title = post.title
        post.delete()
        AuditService.record(actor=_actor(admin), action="CONTENT_POST_DELETED",
                            object_type="content_post", object_id=str(post_id),
                            result="SUCCESS", detail={"title": title})

    @staticmethod
    @transaction.atomic
    def confirm_text(post_id: int, admin, *, expected_updated_at=None) -> ContentPost:
        post = PostService.get(post_id, lock=True)
        PostService.check_version(post.updated_at, expected_updated_at)
        text = render_text(PostService.editable(post)["doc"]).strip()
        if not text:
            raise ApiError("POST_INCOMPLETE", "文案为空", 400, {"missing": ["body"]})
        post.text_confirmed_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        post.text_confirmed_at = timezone.now()
        post.save(update_fields=["text_confirmed_hash", "text_confirmed_at", "updated_at"])
        return post

    @staticmethod
    def is_text_confirmed(post: ContentPost) -> bool:
        text = render_text(PostService.editable(post)["doc"]).strip()
        if not text:
            return False
        return post.text_confirmed_hash == hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def admin_queryset(status=None, q=None):
        qs = ContentPost.objects.all()
        if status:
            qs = qs.filter(status=status)
        if q:
            qs = qs.filter(title__icontains=q)
        return qs

    @staticmethod
    def get(post_id: int, *, lock=False) -> ContentPost:
        qs = ContentPost.objects.select_for_update() if lock else ContentPost.objects.all()
        post = qs.filter(id=post_id).first()
        if post is None:
            raise NotFound("内容不存在")
        return post

    @staticmethod
    def check_version(actual, expected):
        if expected is None:
            return
        try:
            parsed = parse_datetime(expected) if isinstance(expected, str) else None
        except ValueError:
            parsed = None
        if actual is None or actual != parsed:
            raise ApiError("POST_VERSION_CHANGED", "内容版本已变化，请重新打开后确认", 409)

    @staticmethod
    def require_published(post, expected=None):
        if post.status != "PUBLISHED":
            raise ApiError("POST_NOT_PUBLISHED", "请先发布到 OCAP", 409)
        PostService.check_version(post.published_at, expected)

    @staticmethod
    def member_queryset():
        return ContentPost.objects.filter(status="PUBLISHED").order_by("-published_at", "-id")

    @staticmethod
    def render_for_member(post: ContentPost, fmt: str) -> dict:
        tokens = StyleService.resolve_tokens(post.style_key)
        pages = render_pages(post.doc, tokens, fmt=fmt, resolve=_resolver(),
                             page_chars=int(tokens.get("page_chars") or 1500))
        if fmt == "blocks":
            from django.conf import settings
            prefix = (settings.CONTENT_MEDIA_PATH_PREFIX or "").rstrip("/")
            def _strip(blocks):
                # 任意深度：顶层、引用 children、列表 items（块列表的列表）
                for block in blocks or []:
                    if not isinstance(block, dict):
                        continue
                    src = block.get("src") or ""
                    if prefix and src.startswith(prefix):
                        block["src"] = src[len(prefix):]
                    _strip(block.get("children"))
                    for item in block.get("items") or []:
                        _strip(item)

            for page in pages:
                _strip(page.get("blocks", []))
        result = {"id": post.id, "title": post.title,
                  "publication": PostService.publication_out(post),
                  "published_at": post.published_at, "page_count": len(pages), "pages": pages}
        if fmt == "blocks":
            result["theme"] = tokens
        return result

    @staticmethod
    def render_preview(*, doc: Mapping, style_key: str, fmt: str = "html", publish_title: str | None = None) -> dict:
        result = _validate_doc(doc)
        clean = result.doc
        if publish_title is not None:
            _validate_publishable(publish_title, clean)
        tokens = StyleService.resolve_tokens(_validate_style_key(style_key or "builtin:classic"))
        pages = render_pages(clean, tokens, fmt=fmt, resolve=_resolver(),
                             page_chars=int(tokens.get("page_chars") or 1500))
        media = {}
        for media_id in extract_media_ids(clean):
            media[str(media_id)] = sign_media_url(media_id, absolute=True)
        return {"page_count": len(pages), "pages": pages, "media_urls": media,
                "theme": tokens if fmt == "blocks" else None,
                "warnings": list(result.warnings), "warning_total": result.warning_total}

    @staticmethod
    def media_url_map(doc: Mapping, *, ttl_seconds: int | None = None) -> dict[str, str]:
        result = {}
        for media_id in extract_media_ids(doc):
            result[str(media_id)] = sign_media_url(media_id, ttl_seconds=ttl_seconds)
        return result

    @staticmethod
    def summary(post: ContentPost, n: int = 80) -> str:
        text = render_text(post.doc, include_placeholders=False)
        return " ".join(text.split())[:n].rstrip()
