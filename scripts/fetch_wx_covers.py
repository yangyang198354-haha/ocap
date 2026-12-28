#!/usr/bin/env python3
"""从微信原文重新抓取公众号封面，保存到归档文章目录。

用法：
    python scripts/fetch_wx_covers.py --archive data/wx_articles
    python scripts/fetch_wx_covers.py --archive data/wx_articles --refresh --limit 10

封面优先级：cdn_url_235_1（公众号 2.35:1 封面） > og:image > cdn_url。
结果写入每篇文章目录的 cover.jpg / cover.png，并更新 metadata.json。
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from wx_articles.client import (  # noqa: E402
    fetch_article_html,
    fetch_image,
    make_session,
)
from wx_articles.content import guess_extension  # noqa: E402


def _find_cover(page_html: str) -> tuple[str, str]:
    patterns = [
        ("cdn_url_235_1", r"cdn_url_235_1\s*:\s*['\"]([^'\"]+)['\"]"),
        ("og:image", r'<meta\s+property=["\']og:image["\']\s+content=["\'](.*?)["\']'),
        ("cdn_url", r"cdn_url\s*:\s*['\"]([^'\"]+)['\"]"),
        ("cdn_url_1_1", r"cdn_url_1_1\s*:\s*['\"]([^'\"]+)['\"]"),
    ]
    for source, pattern in patterns:
        match = re.search(pattern, page_html, re.I | re.S)
        if match:
            url = match.group(1).strip().replace("&amp;", "&")
            if url:
                if url.startswith("//"):
                    url = "https:" + url
                if url.startswith("http://"):
                    url = "https://" + url[7:]
                return url, source
    return "", ""


def _normalize_cover(data: bytes, content_type: str, url: str) -> tuple[bytes, str]:
    ext = guess_extension(url, content_type, data)
    if ext in {".jpg", ".jpeg", ".png"}:
        return data, ".jpg" if ext == ".jpeg" else ext
    with Image.open(io.BytesIO(data)) as opened:
        image = ImageOps.exif_transpose(opened)
        has_alpha = image.mode in {"RGBA", "LA"} or (
            image.mode == "P" and "transparency" in image.info
        )
        output = io.BytesIO()
        if has_alpha:
            image.convert("RGBA").save(output, format="PNG", optimize=True)
            return output.getvalue(), ".png"
        image.convert("RGB").save(output, format="JPEG", quality=90, optimize=True)
        return output.getvalue(), ".jpg"


def _update_metadata(folder: Path, cover_url: str, source: str, filename: str, content_type: str) -> None:
    path = folder / "metadata.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    meta["cover_url"] = cover_url
    meta["cover_source"] = source
    meta["cover_file"] = filename
    meta["cover_content_type"] = content_type
    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="重新抓取公众号原文封面")
    parser.add_argument("--archive", default="data/wx_articles", help="归档目录")
    parser.add_argument("--refresh", action="store_true", help="已有封面也重新抓取")
    parser.add_argument("--retry-failed", action="store_true", help="只重试 covers.json 中失败的条目")
    parser.add_argument("--limit", type=int, default=0, help="最多处理 N 篇")
    parser.add_argument("--only-key", default="", help="只处理指定 key")
    parser.add_argument("--delay", type=float, default=0.25, help="每篇间隔秒数")
    parser.add_argument("--timeout", type=float, default=40, help="单请求超时秒数")
    args = parser.parse_args(argv)

    base = Path(args.archive).resolve()
    manifest_path = base / "manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    articles = data.get("articles") if isinstance(data, dict) else data
    articles = [a for a in articles if isinstance(a, dict)]
    articles = [a for a in articles if a.get("status") == "downloaded" and a.get("folder")]
    articles.sort(key=lambda a: str(a.get("publish_time") or ""), reverse=True)
    previous_covers: list[dict] = []
    report_path = base / "covers.json"
    if args.retry_failed:
        if report_path.exists():
            previous = json.loads(report_path.read_text(encoding="utf-8"))
            previous_covers = previous.get("covers") or []
            failed_keys = {
                str(c.get("key")) for c in previous_covers if c.get("status") == "failed"
            }
            articles = [a for a in articles if str(a.get("key")) in failed_keys]
    if args.only_key:
        articles = [a for a in articles if str(a.get("key")) == args.only_key]
    if args.limit:
        articles = articles[: args.limit]

    session = make_session()
    stats = {"ok": 0, "skipped": 0, "failed": 0}
    covers: list[dict] = []
    started = time.time()
    print(f"开始抓取封面：{len(articles)} 篇", flush=True)

    for index, article in enumerate(articles, 1):
        title = str(article.get("title") or "")
        folder = base / str(article.get("folder") or "")
        meta_path = folder / "metadata.json"
        existing = {}
        if meta_path.exists():
            try:
                existing = json.loads(meta_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                existing = {}
        existing_cover = str(existing.get("cover_file") or "")
        if existing_cover and (folder / existing_cover).is_file() and not args.refresh:
            stats["skipped"] += 1
            covers.append(
                {
                    "key": article.get("key"),
                    "title": title,
                    "folder": str(article.get("folder")),
                    "cover_file": existing_cover,
                    "cover_url": existing.get("cover_url", ""),
                    "source": existing.get("cover_source", ""),
                    "status": "skipped",
                }
            )
            print(f"[{index}/{len(articles)}] skip {title} | 已有 {existing_cover}", flush=True)
            continue

        try:
            page_html = fetch_article_html(
                session, str(article.get("url") or ""), timeout=args.timeout
            )
            cover_url, cover_source = _find_cover(page_html)
            if not cover_url:
                raise RuntimeError("页面未找到封面字段")
            data_bytes, content_type = fetch_image(
                session, cover_url, str(article.get("url") or ""), timeout=args.timeout
            )
            data_bytes, ext = _normalize_cover(data_bytes, content_type, cover_url)
            filename = "cover" + ext
            for old in folder.glob("cover.*"):
                if old.name != filename:
                    old.unlink(missing_ok=True)
            (folder / filename).write_bytes(data_bytes)
            _update_metadata(folder, cover_url, cover_source, filename, content_type)
            stats["ok"] += 1
            covers.append(
                {
                    "key": article.get("key"),
                    "title": title,
                    "folder": str(article.get("folder")),
                    "cover_file": filename,
                    "cover_url": cover_url,
                    "source": cover_source,
                    "status": "ok",
                }
            )
            print(
                f"[{index}/{len(articles)}] ok {title} | {cover_source} | "
                f"{ext} {len(data_bytes)}B",
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            covers.append(
                {
                    "key": article.get("key"),
                    "title": title,
                    "folder": str(article.get("folder")),
                    "cover_file": "",
                    "cover_url": "",
                    "source": "",
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}"[:300],
                }
            )
            print(f"[{index}/{len(articles)}] FAIL {title} | {exc}", flush=True)
        if args.delay and index < len(articles):
            time.sleep(args.delay)

    if args.retry_failed and previous_covers:
        merged = {str(c.get("key")): c for c in previous_covers}
        for cover in covers:
            merged[str(cover.get("key"))] = cover
        covers = list(merged.values())
    report = {
        "total": len(articles),
        "stats": stats,
        "elapsed_seconds": round(time.time() - started, 1),
        "covers": covers,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("完成：" + json.dumps({k: v for k, v in report.items() if k != "covers"}, ensure_ascii=False))
    print(f"报告：{report_path}")
    return 0 if stats["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
