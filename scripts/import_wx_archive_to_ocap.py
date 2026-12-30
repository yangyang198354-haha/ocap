#!/usr/bin/env python3
"""将 data/wx_articles 的微信文章归档导入 ocap 信息公开（ContentPost）。

在 ocap 后端环境中运行，例如：

    cd /home/yangyang/ocap/backend
    set -a; . ./.env; set +a
    venv/bin/python /tmp/wx_import/scripts/import_wx_archive_to_ocap.py \
        --archive /tmp/wx_import/wx_import.tar.gz --dry-run --limit 5

    venv/bin/python /tmp/wx_import/scripts/import_wx_archive_to_ocap.py \
        --archive /tmp/wx_import/wx_import.tar.gz

脚本按 archive 中的 manifest.json 读取文章，保留原始发布时间、作者、发布地点；
正文转换为内容中心 doc JSON，图片转存到素材库。超过内容中心限制的文章默认跳过。
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterator

# ---------------------------------------------------------------------------
# Django / 路径初始化
# ---------------------------------------------------------------------------


def _find_backend() -> Path:
    env = os.environ.get("OCAP_BACKEND_DIR", "")
    candidates = [
        env,
        str(Path.cwd()),
        str(Path(__file__).resolve().parents[1] / "backend"),
    ]
    for candidate in candidates:
        if candidate and (Path(candidate) / "config" / "settings.py").exists():
            return Path(candidate).resolve()
    raise SystemExit(
        "找不到 ocap 后端目录；请设置 OCAP_BACKEND_DIR 或在 backend 目录下运行。"
    )


BACKEND_DIR = _find_backend()
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.accounts.models import AdminAccount  # noqa: E402
from apps.content.conf import ContentSettings  # noqa: E402
from apps.content.media import MediaService  # noqa: E402
from apps.content.models import ContentPost, MediaItem  # noqa: E402
from apps.content.posts import PostService  # noqa: E402
from apps.content.richtext import (  # noqa: E402
    DocValidationError,
    extract_media_ids,
    render_text,
    validate_doc_ex,
)

from wx_articles.content import Node, _plain_text, iter_nodes, parse_fragment  # noqa: E402

MAX_CHARS = 100000
MAX_NODES = 20000
DEFAULT_MAX_DOC_BYTES = 1048576
DEFAULT_IMAGE_MAX_BYTES = 10485760

INLINE_MARKS = {
    "strong": "bold",
    "b": "bold",
    "em": "italic",
    "i": "italic",
    "u": "underline",
    "s": "strike",
    "del": "strike",
    "strike": "strike",
}

BLOCK_CONTAINERS = {
    "p",
    "div",
    "section",
    "article",
    "header",
    "footer",
    "figure",
    "figcaption",
    "main",
    "body",
    "dl",
    "dt",
    "dd",
    "pre",
    "form",
    "fieldset",
}


# ---------------------------------------------------------------------------
# 归档读取（目录或 tar.gz）
# ---------------------------------------------------------------------------


class ArchiveReader:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.mode = "dir" if self.path.is_dir() else "tar"
        self.tar: tarfile.TarFile | None = None
        self.members: dict[str, tarfile.TarInfo] = {}
        if self.mode == "dir":
            self.root = self.path
        else:
            self.tar = tarfile.open(self.path, "r:*")
            for member in self.tar.getmembers():
                if member.isfile():
                    self.members[member.name.lstrip("./")] = member

    def read(self, relative: str) -> bytes | None:
        relative = relative.lstrip("./")
        if self.mode == "dir":
            path = self.root / relative
            return path.read_bytes() if path.is_file() else None
        member = self.members.get(relative)
        if member is None:
            return None
        handle = self.tar.extractfile(member)
        return handle.read() if handle else None

    def image_names(self, folder: str) -> list[str]:
        prefix = f"{folder}/images/"
        if self.mode == "dir":
            images_dir = self.root / folder / "images"
            if not images_dir.is_dir():
                return []
            return sorted(p.name for p in images_dir.iterdir() if p.is_file())
        return sorted(
            name[len(prefix):]
            for name in self.members
            if name.startswith(prefix) and "/" not in name[len(prefix):]
        )

    def close(self) -> None:
        if self.tar is not None:
            self.tar.close()


# ---------------------------------------------------------------------------
# HTML -> 内容中心 doc
# ---------------------------------------------------------------------------


def extract_content_fragment(page_html: str) -> str | None:
    match = re.search(r'<div class="content">(.*)</div>\s*</article>', page_html, re.S)
    if match:
        return match.group(1)
    return None


def _merge_text(nodes: list[dict]) -> list[dict]:
    merged: list[dict] = []
    for node in nodes:
        if node.get("type") == "text":
            text = node.get("text") or ""
            if not text:
                continue
            if (
                merged
                and merged[-1].get("type") == "text"
                and merged[-1].get("marks") == node.get("marks")
            ):
                merged[-1]["text"] += text
            else:
                merged.append(node)
        elif node.get("type") == "hardBreak":
            merged.append(node)
    # 去掉首尾空白文本节点
    while merged and merged[0].get("type") == "text":
        merged[0]["text"] = merged[0]["text"].lstrip()
        if merged[0]["text"]:
            break
        merged.pop(0)
    while merged and merged[-1].get("type") == "text":
        merged[-1]["text"] = merged[-1]["text"].rstrip()
        if merged[-1]["text"]:
            break
        merged.pop()
    return merged


def _inline(node: Node, marks: list[dict] | None = None) -> list[dict]:
    marks = list(marks or [])
    if node.tag == "#removed":
        return []
    if node.text is not None:
        text = re.sub(r"\s+", " ", node.text)
        if not text:
            return []
        item: dict[str, Any] = {"type": "text", "text": text}
        if marks:
            item["marks"] = marks
        return [item]
    tag = (node.tag or "").lower()
    if tag == "br":
        return [{"type": "hardBreak"}]
    if tag == "img":
        return []
    if tag in INLINE_MARKS:
        return _inline_children(node, marks + [{"type": INLINE_MARKS[tag]}])
    if tag == "a":
        href = (node.attrs.get("href") or "").strip()
        if href.startswith(("http://", "https://", "mailto:", "tel:")):
            return _inline_children(
                node, marks + [{"type": "link", "attrs": {"href": href}}]
            )
        return _inline_children(node, marks)
    return _inline_children(node, marks)


def _inline_children(node: Node, marks: list[dict] | None = None) -> list[dict]:
    result: list[dict] = []
    for child in node.children:
        result.extend(_inline(child, marks))
    return _merge_text(result)


def _image_block(node: Node, resolve_image: Callable[[str], str | None]) -> dict | None:
    source = (node.attrs.get("src") or node.attrs.get("data-src") or "").strip()
    if not source:
        return None
    media_id = resolve_image(source)
    if not media_id:
        return None
    return {
        "type": "image",
        "attrs": {
            "mediaId": media_id,
            "alt": (node.attrs.get("alt") or "")[:200],
        },
    }


def _table_blocks(
    table: Node, resolve_image: Callable[[str], str | None]
) -> list[dict]:
    blocks: list[dict] = []
    for row in (n for n in iter_nodes(table) if (n.tag or "").lower() == "tr"):
        cells = []
        for cell in row.children:
            if (cell.tag or "").lower() not in {"td", "th"}:
                continue
            text = re.sub(r"\s+", " ", _plain_text(cell)).strip()
            if text:
                cells.append(text)
        if cells:
            blocks.append(
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": " ｜ ".join(cells)}],
                }
            )
    return blocks


def _list_block(
    node: Node, resolve_image: Callable[[str], str | None]
) -> dict | None:
    ordered = (node.tag or "").lower() == "ol"
    items: list[dict] = []
    for child in node.children:
        if (child.tag or "").lower() != "li":
            continue
        inner: list[dict] = []
        _convert_children(child, inner, resolve_image)
        if inner:
            items.append({"type": "listItem", "content": inner})
    if not items:
        return None
    if ordered:
        try:
            start = int(node.attrs.get("start") or 1)
        except (TypeError, ValueError):
            start = 1
        return {"type": "orderedList", "attrs": {"start": min(max(start, 1), 9999)}, "content": items}
    return {"type": "bulletList", "content": items}


def _flush_inline(buffer: list[Node], blocks: list[dict], marks: list[dict] | None = None) -> None:
    nodes: list[dict] = []
    for child in buffer:
        nodes.extend(_inline(child, marks))
    nodes = _merge_text(nodes)
    if not nodes:
        return
    if all(node.get("type") == "hardBreak" for node in nodes):
        return
    blocks.append({"type": "paragraph", "content": nodes})


def _convert_children(
    node: Node,
    blocks: list[dict],
    resolve_image: Callable[[str], str | None],
    marks: list[dict] | None = None,
) -> None:
    buffer: list[Node] = []

    def flush() -> None:
        if buffer:
            _flush_inline(buffer, blocks, marks)
            buffer.clear()

    for child in node.children:
        tag = (child.tag or "").lower()
        if tag == "img":
            flush()
            block = _image_block(child, resolve_image)
            if block:
                blocks.append(block)
        elif tag == "table":
            flush()
            blocks.extend(_table_blocks(child, resolve_image))
        elif tag in {"ul", "ol"}:
            flush()
            block = _list_block(child, resolve_image)
            if block:
                blocks.append(block)
        elif tag == "blockquote":
            flush()
            inner: list[dict] = []
            _convert_children(child, inner, resolve_image)
            if inner:
                blocks.append({"type": "blockquote", "content": inner})
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            flush()
            level = min(int(tag[1]), 4)
            content = _inline_children(child, marks)
            content = _merge_text(content)
            if content:
                blocks.append(
                    {"type": "heading", "attrs": {"level": level}, "content": content}
                )
        elif tag == "hr":
            flush()
            blocks.append({"type": "horizontalRule"})
        elif tag == "br":
            buffer.append(child)
        elif tag in BLOCK_CONTAINERS:
            flush()
            _convert_children(child, blocks, resolve_image, marks)
        else:
            buffer.append(child)
    flush()


def convert_doc(
    fragment: str, resolve_image: Callable[[str], str | None]
) -> dict:
    root = parse_fragment(fragment)
    blocks: list[dict] = []
    _convert_children(root, blocks, resolve_image)
    return {"type": "doc", "content": blocks}


def doc_metrics(doc: dict) -> tuple[int, int]:
    text_chars = 0
    node_count = 0

    def walk(node: dict) -> None:
        nonlocal text_chars, node_count
        node_count += 1
        text_chars += len(node.get("text") or "")
        for child in node.get("content") or []:
            walk(child)

    walk(doc)
    return text_chars, node_count


def ensure_non_empty(doc: dict, source_url: str) -> dict:
    text = render_text(doc).strip()
    media_ids = extract_media_ids(doc)
    if text or media_ids:
        return doc
    paragraph = {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "本文为视频/媒体类内容，微信原文："},
            {"type": "text", "text": source_url,
             "marks": [{"type": "link", "attrs": {"href": source_url}}]},
        ],
    }
    return {"type": "doc", "content": [paragraph]}


# ---------------------------------------------------------------------------
# 图片
# ---------------------------------------------------------------------------


def _normalize_image(data: bytes, filename: str) -> tuple[bytes, str]:
    ext = Path(filename).suffix.lower()
    if ext in {".jpg", ".jpeg", ".png"}:
        return data, filename
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Pillow 不可用，无法转换非 jpg/png 图片") from exc
    with Image.open(io.BytesIO(data)) as opened:
        image = ImageOps.exif_transpose(opened)
        has_alpha = image.mode in {"RGBA", "LA"} or (
            image.mode == "P" and "transparency" in image.info
        )
        output = io.BytesIO()
        if has_alpha:
            image.convert("RGBA").save(output, format="PNG", optimize=True)
            return output.getvalue(), Path(filename).stem + ".png"
        image.convert("RGB").save(output, format="JPEG", quality=90, optimize=True)
        return output.getvalue(), Path(filename).stem + ".jpg"


class MediaImporter:
    def __init__(self, archive: ArchiveReader, admin_id: int, dry_run: bool):
        self.archive = archive
        self.admin_id = admin_id
        self.dry_run = dry_run
        self.global_cache: dict[str, str] = {}
        self.uploaded = 0
        self.reused = 0
        self.failed = 0

    def resolver(self, folder: str, title: str) -> Callable[[str], str | None]:
        local_cache: dict[str, str] = {}

        def resolve(source: str) -> str | None:
            if not source or source.startswith(("http://", "https://", "data:")):
                return None
            if source.startswith("images/"):
                relative = f"{folder}/{source}"
                filename = Path(source).name
            elif source.startswith(f"{folder}/"):
                relative = source
                filename = Path(source).name
            else:
                relative = f"{folder}/images/{Path(source).name}"
                filename = Path(source).name
            if relative in local_cache:
                return local_cache[relative]

            data = self.archive.read(relative)
            if data is None:
                self.failed += 1
                print(f"    [图片缺失] {relative}")
                return None
            digest = hashlib.sha256(data).hexdigest()
            if digest in self.global_cache:
                local_cache[relative] = self.global_cache[digest]
                self.reused += 1
                return self.global_cache[digest]
            if self.dry_run:
                media_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"wx-archive:{relative}"))
                self.global_cache[digest] = media_id
                local_cache[relative] = media_id
                self.reused += 1
                return media_id

            existing = MediaItem.objects.filter(
                sha256=digest, media_type="IMAGE", state="SAVED"
            ).first()
            if existing and (Path(settings.MEDIA_ROOT) / existing.storage_path).is_file():
                media_id = str(existing.id)
                self.global_cache[digest] = media_id
                local_cache[relative] = media_id
                self.reused += 1
                return media_id

            try:
                normalized, normalized_name = _normalize_image(data, filename)
            except Exception as exc:  # noqa: BLE001
                self.failed += 1
                print(f"    [图片转换失败] {relative}: {exc}")
                return None
            max_bytes = int(
                ContentSettings.get("content.media.image_max_bytes")
                or DEFAULT_IMAGE_MAX_BYTES
            )
            try:
                item = MediaService.store_stream(
                    chunks=[normalized],
                    media_type="IMAGE",
                    source="UPLOAD",
                    state="SAVED",
                    title=f"微信归档：{title} - {normalized_name}"[:255],
                    original_name=normalized_name[:255],
                    max_bytes=max_bytes,
                    ai_job_id=None,
                    admin_id=self.admin_id,
                )
            except Exception as exc:  # noqa: BLE001
                self.failed += 1
                print(f"    [图片入库失败] {relative}: {exc}")
                return None
            media_id = str(item.id)
            self.uploaded += 1
            self.global_cache[digest] = media_id
            local_cache[relative] = media_id
            return media_id

        return resolve

    def import_cover(self, folder: str, title: str) -> str | None:
        """导入公众号后台封面（fetch_wx_covers.py 抓取的 cover.jpg/png）。

        没有封面文件时返回 None，由调用方回退到正文首图。
        """
        filename = ""
        meta_raw = self.archive.read(f"{folder}/metadata.json")
        if meta_raw:
            try:
                metadata = json.loads(meta_raw.decode("utf-8"))
                filename = str(metadata.get("cover_file") or "")
            except json.JSONDecodeError:
                filename = ""
        if not filename:
            for candidate in ("cover.jpg", "cover.jpeg", "cover.png"):
                if self.archive.read(f"{folder}/{candidate}") is not None:
                    filename = candidate
                    break
        if not filename:
            return None

        relative = f"{folder}/{filename}"
        data = self.archive.read(relative)
        if data is None:
            return None
        digest = hashlib.sha256(data).hexdigest()
        if digest in self.global_cache:
            return self.global_cache[digest]

        if self.dry_run:
            media_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"wx-archive-cover:{relative}"))
            self.global_cache[digest] = media_id
            self.reused += 1
            return media_id

        existing = MediaItem.objects.filter(
            sha256=digest, media_type="IMAGE", state="SAVED"
        ).first()
        if existing and (Path(settings.MEDIA_ROOT) / existing.storage_path).is_file():
            media_id = str(existing.id)
            self.global_cache[digest] = media_id
            self.reused += 1
            return media_id

        try:
            normalized, normalized_name = _normalize_image(data, filename)
        except Exception as exc:  # noqa: BLE001
            self.failed += 1
            print(f"    [封面转换失败] {relative}: {exc}")
            return None
        max_bytes = int(
            ContentSettings.get("content.media.image_max_bytes")
            or DEFAULT_IMAGE_MAX_BYTES
        )
        try:
            item = MediaService.store_stream(
                chunks=[normalized],
                media_type="IMAGE",
                source="UPLOAD",
                state="SAVED",
                title=f"微信归档封面：{title} - {normalized_name}"[:255],
                original_name=normalized_name[:255],
                max_bytes=max_bytes,
                ai_job_id=None,
                admin_id=self.admin_id,
            )
        except Exception as exc:  # noqa: BLE001
            self.failed += 1
            print(f"    [封面入库失败] {relative}: {exc}")
            return None
        media_id = str(item.id)
        self.uploaded += 1
        self.global_cache[digest] = media_id
        return media_id


# ---------------------------------------------------------------------------
# 导入
# ---------------------------------------------------------------------------


def article_tags(article: dict) -> list[str]:
    """话题标签与公众号合集合并为网站标签，口径同后端：去 #、20 字、10 个。"""
    tags: list[str] = []
    for raw_tag in [*(article.get("tags") or []), *(article.get("albums") or [])]:
        tag = str(raw_tag).strip().lstrip("#").strip()
        if tag and len(tag) <= 20 and tag not in tags:
            tags.append(tag)
        if len(tags) >= 10:
            break
    return tags


def parse_publish_time(value: str | None):
    if not value:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(text, fmt)
        except ValueError:
            continue
        return timezone.make_aware(dt, timezone.get_current_timezone())
    return None


def _load_manifest(archive: ArchiveReader) -> list[dict]:
    raw = archive.read("manifest.json")
    if raw is None:
        raise SystemExit("归档中缺少 manifest.json")
    data = json.loads(raw.decode("utf-8"))
    articles = data.get("articles") if isinstance(data, dict) else data
    if not isinstance(articles, list):
        raise SystemExit("manifest.json 格式不正确")
    result = [a for a in articles if isinstance(a, dict)]
    result.sort(key=lambda a: str(a.get("publish_time") or ""), reverse=True)
    return result


def _find_existing(article: dict, published_at) -> ContentPost | None:
    source_key = str(article.get("key") or "")
    if source_key:
        try:
            found = ContentPost.objects.filter(
                publication__source_key=source_key
            ).first()
            if found:
                return found
        except Exception:
            pass
    return ContentPost.objects.filter(
        title=str(article.get("title") or "").strip(),
        published_at=published_at,
    ).first()


def import_one(
    article: dict,
    archive: ArchiveReader,
    media: MediaImporter,
    *,
    admin_id: int,
    max_doc_bytes: int,
    update: bool,
    skip_large: bool,
    dry_run: bool,
    tags_only: bool = False,
) -> tuple[str, str]:
    title = str(article.get("title") or "").strip()[:200]
    folder = str(article.get("folder") or "")
    url = str(article.get("url") or "")
    if not title or not folder:
        return "skipped", "缺少标题或文件夹"
    published_at = parse_publish_time(str(article.get("publish_time") or ""))
    if published_at is None:
        return "skipped", "发布时间格式不合法"

    tags = article_tags(article)

    if tags_only:
        # 只回填 publication.tags，不转换正文、不上传媒体、不覆盖其他发布信息。
        existing = None if dry_run else _find_existing(article, published_at)
        if existing is None:
            return "skipped", "网站中不存在对应文章，跳过标签回填"
        if dry_run:
            return "updated", f"标签 {len(tags)} 个（dry-run）：{'、'.join(tags)}"
        current = [str(t) for t in (existing.publication.get("tags") or [])]
        if current == tags:
            return "skipped", "标签无变化"
        existing.publication = {**existing.publication, "tags": tags}
        existing.save(update_fields=["publication", "updated_at"])
        return "updated", f"标签 {len(tags)} 个：{'、'.join(tags) or '（空）'}"

    content_html = archive.read(f"{folder}/content.html")
    if content_html is None:
        return "skipped", "缺少 content.html"
    fragment = extract_content_fragment(content_html.decode("utf-8", errors="replace"))

    # 先按归档 HTML 判断原始规模，超过内容中心限制的直接跳过
    if fragment:
        raw_root = parse_fragment(fragment)
        raw_text = len(_plain_text(raw_root))
        raw_nodes = sum(1 for _ in iter_nodes(raw_root))
        if skip_large and (raw_text > MAX_CHARS or raw_nodes > MAX_NODES):
            return "skipped", f"超过内容中心限制（{raw_text} 字 / {raw_nodes} 节点）"

    resolve_image = media.resolver(folder, title)
    doc = (
        convert_doc(fragment, resolve_image)
        if fragment
        else {"type": "doc", "content": []}
    )
    doc = ensure_non_empty(doc, url)
    text_chars, node_count = doc_metrics(doc)
    if skip_large and (text_chars > MAX_CHARS or node_count > MAX_NODES):
        return "skipped", f"转换后仍超限（{text_chars} 字 / {node_count} 节点）"
    try:
        result = validate_doc_ex(doc, max_bytes=max_doc_bytes)
    except DocValidationError as exc:
        return "skipped", f"正文校验失败：{exc.reason} @ {exc.path}"
    clean_doc = result.doc
    if not render_text(clean_doc).strip() and not extract_media_ids(clean_doc):
        return "skipped", "正文为空"

    author = str(article.get("author") or article.get("account") or "未知").strip()[:64]
    location = str(article.get("location") or "未知").strip()[:64]
    source_key = str(article.get("key") or "")
    publication = {
        "author": author,
        "location": location,
        "source": "wechat_archive",
        "source_url": url,
        "source_key": source_key,
        "archive_publish_time": str(article.get("publish_time") or ""),
        "tags": tags,
    }

    # 公众号后台专属封面（cover.jpg）优先；缺失时回退正文首图。
    archive_cover_id = media.import_cover(folder, title)

    existing = None if dry_run else _find_existing(article, published_at)
    if existing and not update:
        return "skipped", "已存在且未启用更新"
    if existing:
        if archive_cover_id:
            # 封面已更换为微信原图，旧裁剪坐标不再适用，交由默认居中裁剪。
            publication["cover_media_id"] = archive_cover_id
            publication.pop("cover_crop", None)
        else:
            for key in ("cover_media_id", "cover_crop"):
                if existing.publication.get(key):
                    publication[key] = existing.publication[key]
    elif archive_cover_id:
        publication["cover_media_id"] = archive_cover_id
    else:
        media_ids = extract_media_ids(clean_doc)
        if media_ids:
            publication["cover_media_id"] = str(media_ids[0])

    text = render_text(clean_doc).strip()
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

    if dry_run:
        return ("updated" if existing else "created"), (
            f"{text_chars} 字 / {node_count} 节点 / "
            f"{len(extract_media_ids(clean_doc))} 图"
        )

    with transaction.atomic():
        if existing:
            existing.title = title
            existing.doc = clean_doc
            existing.style_key = "builtin:classic"
            existing.publication = publication
            existing.status = "PUBLISHED"
            existing.published_at = published_at
            existing.revision = None
            existing.text_confirmed_hash = text_hash
            existing.text_confirmed_at = timezone.now()
            existing.updated_by_admin_id = admin_id
            existing.save()
            post = existing
            action = "updated"
        else:
            post = ContentPost.objects.create(
                title=title,
                doc=clean_doc,
                style_key="builtin:classic",
                revision=None,
                publication=publication,
                status="PUBLISHED",
                published_at=published_at,
                text_confirmed_hash=text_hash,
                text_confirmed_at=timezone.now(),
                created_by_admin_id=admin_id,
                created_by_label="微信归档",
                updated_by_admin_id=admin_id,
            )
            action = "created"
        PostService._sync_media(post)
    return action, (
        f"{text_chars} 字 / {node_count} 节点 / "
        f"{len(extract_media_ids(clean_doc))} 图"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="将微信文章归档导入 ocap 信息公开（ContentPost）"
    )
    parser.add_argument("--archive", required=True, help="归档目录或 tar.gz 路径")
    parser.add_argument("--dry-run", action="store_true", help="只转换校验，不写数据库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理 N 篇")
    parser.add_argument("--offset", type=int, default=0, help="跳过前 N 篇")
    parser.add_argument("--only-key", default="", help="只处理指定 key")
    parser.add_argument("--admin-id", type=int, default=0, help="创建人管理员 ID，默认取第一个管理员")
    parser.add_argument("--max-doc-bytes", type=int, default=0, help="正文 JSON 字节上限")
    parser.add_argument("--no-update", action="store_true", help="已存在时跳过")
    parser.add_argument(
        "--no-skip-large", action="store_true", help="不要跳过超限文章（通常会校验失败）"
    )
    parser.add_argument(
        "--tags-only",
        action="store_true",
        help="只回填 publication.tags（话题+合集），不转换正文、不上传媒体",
    )
    args = parser.parse_args(argv)

    admin_id = args.admin_id
    if not admin_id:
        try:
            admin = AdminAccount.objects.filter(is_active=True).order_by("id").first()
            admin_id = admin.id if admin else 0
        except Exception:
            admin_id = 0
    if args.max_doc_bytes:
        max_doc_bytes = args.max_doc_bytes
    else:
        try:
            max_doc_bytes = int(
                ContentSettings.get("content.post.max_doc_bytes")
                or DEFAULT_MAX_DOC_BYTES
            )
        except Exception:
            max_doc_bytes = DEFAULT_MAX_DOC_BYTES

    archive = ArchiveReader(args.archive)
    try:
        articles = _load_manifest(archive)
        if args.only_key:
            articles = [a for a in articles if str(a.get("key")) == args.only_key]
        articles = [a for a in articles if a.get("status") == "downloaded"]
        if args.offset:
            articles = articles[args.offset:]
        if args.limit:
            articles = articles[: args.limit]

        media = MediaImporter(archive, admin_id, args.dry_run)
        counts = {"created": 0, "updated": 0, "skipped": 0, "failed": 0}
        details: list[dict] = []
        started = time.time()
        print(
            f"开始导入：{len(articles)} 篇，admin_id={admin_id}，"
            f"dry_run={args.dry_run}，update={not args.no_update}，"
            f"skip_large={not args.no_skip_large}，tags_only={args.tags_only}"
        )
        for index, article in enumerate(articles, 1):
            title = str(article.get("title") or "")
            try:
                action, note = import_one(
                    article,
                    archive,
                    media,
                    admin_id=admin_id,
                    max_doc_bytes=max_doc_bytes,
                    update=not args.no_update,
                    skip_large=not args.no_skip_large,
                    dry_run=args.dry_run,
                    tags_only=args.tags_only,
                )
            except Exception as exc:  # noqa: BLE001
                action, note = "failed", f"{type(exc).__name__}: {exc}"
            counts[action] = counts.get(action, 0) + 1
            details.append(
                {
                    "title": title,
                    "key": article.get("key"),
                    "status": action,
                    "note": note,
                }
            )
            print(f"[{index}/{len(articles)}] {action} {title} | {note}", flush=True)
            if args.limit and index >= args.limit:
                break
        elapsed = time.time() - started
        summary = {
            "total": len(articles),
            "counts": counts,
            "media_uploaded": media.uploaded,
            "media_reused": media.reused,
            "media_failed": media.failed,
            "elapsed_seconds": round(elapsed, 1),
            "details": details,
        }
        print("完成：" + json.dumps(
            {k: v for k, v in summary.items() if k != "details"},
            ensure_ascii=False,
        ))
        report_path = Path("/tmp/wx_import_report.json") if os.name != "nt" else Path("wx_import_report.json")
        try:
            report_path.write_text(
                json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(f"报告：{report_path}")
        except OSError as exc:
            print(f"报告写入失败：{exc}")
        return 0 if counts.get("failed", 0) == 0 else 1
    finally:
        archive.close()


if __name__ == "__main__":
    raise SystemExit(main())
