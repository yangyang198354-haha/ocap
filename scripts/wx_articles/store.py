from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

STATUS_LABELS = {
    "pending": "待下载",
    "downloaded": "已下载",
    "failed": "失败",
    "skipped": "跳过",
}

CSV_FIELDS = [
    ("index", "序号"),
    ("publish_time", "发布时间"),
    ("title", "主题（标题）"),
    ("digest", "摘要"),
    ("author", "作者"),
    ("location", "发布地点"),
    ("tags_display", "标签"),
    ("url", "链接"),
    ("folder", "文件夹"),
    ("status_display", "状态"),
    ("image_count", "图片数"),
    ("error", "备注"),
    ("first_seen_at", "首次抓取"),
    ("updated_at", "最近更新"),
]

RESERVED_WINDOWS_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    return re.sub(r"\s+", " ", text).strip()


def as_text_list(value: Any) -> list[Any]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return value
    return []


def normalize_url(url: Any) -> str:
    text = clean_text(url)
    if text.startswith("//"):
        text = "https:" + text
    return text


def make_key(url: str, title: str = "", publish_time: str = "") -> str:
    """生成稳定标识；普通文章用 /s/ 短链，临时链接用 URL 哈希。"""
    text = normalize_url(url)
    match = re.search(r"/s/([A-Za-z0-9_-]+)", text)
    if match:
        return "s:" + match.group(1)
    if text:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
        return "u:" + digest
    raw = f"{publish_time}|{title}".encode("utf-8")
    return "h:" + hashlib.sha1(raw).hexdigest()[:16]


def to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def sanitize_name(title: str, max_len: int = 100) -> str:
    name = (title or "").strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if len(name) > max_len:
        name = name[:max_len].rstrip(" .")
    if not name:
        name = "article"
    if name.upper() in RESERVED_WINDOWS_NAMES:
        name += "_"
    return name


class Manifest:
    """维护 manifest.json / manifest.csv，文章按标题分配文件夹。"""

    def __init__(self, out_dir: Path):
        self.out_dir = Path(out_dir)
        self.json_path = self.out_dir / "manifest.json"
        self.csv_path = self.out_dir / "manifest.csv"
        self.data: dict[str, Any] = {
            "version": 1,
            "account": "",
            "updated_at": now_str(),
            "articles": [],
        }
        self._used_folders: set[str] = set()

    # ---------- 读写 ----------

    def load(self) -> "Manifest":
        if self.json_path.exists():
            raw = json.loads(self.json_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("articles"), list):
                self.data = raw
            elif isinstance(raw, list):
                self.data["articles"] = raw
        self.data.setdefault("articles", [])
        self._used_folders = {
            str(a.get("folder") or "") for a in self.data["articles"] if a.get("folder")
        }
        return self

    def save(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.data["updated_at"] = now_str()
        self.data["articles"].sort(
            key=lambda a: (str(a.get("publish_time") or ""), str(a.get("title") or "")),
            reverse=True,
        )
        payload = json.dumps(self.data, ensure_ascii=False, indent=2)
        tmp = self.json_path.with_name(self.json_path.name + ".tmp")
        tmp.write_text(payload, encoding="utf-8")
        os.replace(tmp, self.json_path)
        self._write_csv()

    def _write_csv(self) -> None:
        with self.csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow([label for _, label in CSV_FIELDS])
            for index, article in enumerate(self.data["articles"], 1):
                tags = list(
                    dict.fromkeys(
                        [
                            *as_text_list(article.get("tags")),
                            *as_text_list(article.get("albums")),
                        ]
                    )
                )
                row = {
                    "index": index,
                    "publish_time": article.get("publish_time", ""),
                    "title": article.get("title", ""),
                    "digest": article.get("digest", ""),
                    "author": article.get("author", ""),
                    "location": article.get("location", "") or "-",
                    "tags_display": " / ".join(tags),
                    "url": article.get("url", ""),
                    "folder": article.get("folder", ""),
                    "status_display": STATUS_LABELS.get(
                        article.get("status", "pending"), article.get("status", "")
                    ),
                    "image_count": article.get("image_count", 0),
                    "error": article.get("error", ""),
                    "first_seen_at": article.get("first_seen_at", ""),
                    "updated_at": article.get("updated_at", ""),
                }
                writer.writerow([row.get(key, "") for key, _ in CSV_FIELDS])

    # ---------- 查询与更新 ----------

    @property
    def articles(self) -> list[dict[str, Any]]:
        return self.data["articles"]

    def find(self, incoming: dict[str, Any]) -> dict[str, Any] | None:
        key = incoming.get("key")
        url = normalize_url(incoming.get("url"))
        title = clean_text(incoming.get("title"))
        publish_time = clean_text(incoming.get("publish_time"))
        for article in self.articles:
            if key and article.get("key") == key:
                return article
        for article in self.articles:
            if url and normalize_url(article.get("url")) == url:
                return article
        if title and publish_time:
            for article in self.articles:
                if (
                    clean_text(article.get("title")) == title
                    and clean_text(article.get("publish_time")) == publish_time
                ):
                    return article
        return None

    def upsert(self, incoming: dict[str, Any]) -> dict[str, Any] | None:
        title = clean_text(incoming.get("title"))
        url = normalize_url(incoming.get("url"))
        if not title or not url:
            return None

        entry = dict(incoming)
        entry["title"] = title
        entry["url"] = url
        entry["key"] = entry.get("key") or make_key(url, title, entry.get("publish_time", ""))
        entry["publish_time"] = clean_text(entry.get("publish_time"))
        entry["digest"] = clean_text(entry.get("digest"))
        entry["author"] = clean_text(entry.get("author"))
        entry["location"] = clean_text(entry.get("location"))
        entry["tags"] = [
            clean_text(t) for t in as_text_list(entry.get("tags")) if clean_text(t)
        ]
        entry["albums"] = [
            clean_text(t) for t in as_text_list(entry.get("albums")) if clean_text(t)
        ]

        existing = self.find(entry)
        if existing is not None:
            # 临时链接变成永久链接时保留原文件夹和下载状态
            if entry.get("key") and existing.get("key") != entry["key"]:
                existing["key"] = entry["key"]
            for field, value in entry.items():
                if field in {
                    "folder",
                    "status",
                    "downloaded_at",
                    "content_hash",
                    "first_seen_at",
                    "image_count",
                    "image_errors",
                    "downloaded_source_update_time",
                }:
                    continue
                if field in {"tags", "albums"}:
                    if value:
                        existing[field] = value
                    else:
                        existing.setdefault(field, [])
                    continue
                if value not in (None, ""):
                    existing[field] = value
                elif field not in existing:
                    existing[field] = value
            existing["updated_at"] = now_str()
            return existing

        article: dict[str, Any] = {
            "key": entry["key"],
            "title": title,
            "publish_time": entry.get("publish_time", ""),
            "digest": entry.get("digest", ""),
            "author": entry.get("author", ""),
            "account": entry.get("account", ""),
            "location": entry.get("location", ""),
            "tags": entry.get("tags", []),
            "albums": entry.get("albums", []),
            "url": url,
            "folder": entry.get("folder", ""),
            "status": entry.get("status", "pending"),
            "error": entry.get("error", ""),
            "image_count": entry.get("image_count", 0),
            "image_errors": entry.get("image_errors", []),
            "content_hash": entry.get("content_hash", ""),
            "read_num": entry.get("read_num"),
            "like_num": entry.get("like_num"),
            "share_num": entry.get("share_num"),
            "recommend_num": entry.get("recommend_num"),
            "comment_num": entry.get("comment_num"),
            "source": entry.get("source", ""),
            "source_update_time": entry.get("source_update_time"),
            "downloaded_source_update_time": entry.get(
                "downloaded_source_update_time"
            ),
            "first_seen_at": entry.get("first_seen_at") or now_str(),
            "updated_at": now_str(),
            "downloaded_at": entry.get("downloaded_at", ""),
        }
        self.articles.append(article)
        return article

    def _folder_available(self, candidate: str) -> bool:
        if candidate in self._used_folders:
            return False
        path = self.out_dir / candidate
        if not path.exists():
            return True
        # 上次中断可能留下空目录，复用而不是再追加 __2
        return not any(child.is_file() for child in path.rglob("*"))

    def allocate_folder(self, article: dict[str, Any]) -> str:
        existing = str(article.get("folder") or "")
        if existing:
            self._used_folders.add(existing)
            return existing

        max_len = 100
        while True:
            base = sanitize_name(article.get("title", ""), max_len=max_len)
            candidate = base
            suffix = 2
            while not self._folder_available(candidate):
                candidate = f"{base}__{suffix}"
                suffix += 1
            probe = self.out_dir / candidate / "images" / "img_001.jpg"
            if len(str(probe)) < 245 or max_len <= 30:
                break
            max_len -= 10

        article["folder"] = candidate
        self._used_folders.add(candidate)
        return candidate
