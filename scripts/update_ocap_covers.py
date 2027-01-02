#!/usr/bin/env python3
"""用归档中重新抓取的公众号封面更新 ocap 信息公开封面。

在 ocap 后端环境中运行：

    cd /home/yangyang/ocap/backend
    set -a; . ./.env; set +a
    venv/bin/python /tmp/wx_cover/scripts/update_ocap_covers.py \
        --bundle /tmp/wx_cover/wx_covers.tar.gz --dry-run --limit 3

    venv/bin/python /tmp/wx_cover/scripts/update_ocap_covers.py \
        --bundle /tmp/wx_cover/wx_covers.tar.gz
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tarfile
import time
from pathlib import Path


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
    raise SystemExit("找不到 ocap 后端目录；请设置 OCAP_BACKEND_DIR 或在 backend 目录下运行。")


BACKEND_DIR = _find_backend()
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.content.conf import ContentSettings  # noqa: E402
from apps.content.media import MediaService  # noqa: E402
from apps.content.models import ContentPost, MediaItem  # noqa: E402
from apps.content.posts import PostService  # noqa: E402

DEFAULT_IMAGE_MAX_BYTES = 10485760


class Bundle:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.mode = "dir" if self.path.is_dir() else "tar"
        self.tar = None
        self.members = {}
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

    def close(self):
        if self.tar is not None:
            self.tar.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="用公众号原封面更新信息公开封面")
    parser.add_argument("--bundle", required=True, help="封面目录或 tar.gz")
    parser.add_argument("--dry-run", action="store_true", help="只检查，不写数据库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理 N 篇")
    parser.add_argument("--admin-id", type=int, default=1, help="管理员 ID")
    args = parser.parse_args(argv)

    bundle = Bundle(args.bundle)
    try:
        raw = bundle.read("covers.json")
        if raw is None:
            raise SystemExit("封面包缺少 covers.json")
        report = json.loads(raw.decode("utf-8"))
        covers = [c for c in report.get("covers") or [] if isinstance(c, dict)]
        covers = [c for c in covers if c.get("status") in {"ok", "skipped"} and c.get("cover_file")]
        if args.limit:
            covers = covers[: args.limit]

        stats = {"updated": 0, "skipped": 0, "failed": 0}
        details = []
        started = time.time()
        max_bytes = int(
            ContentSettings.get("content.media.image_max_bytes") or DEFAULT_IMAGE_MAX_BYTES
        )
        print(f"开始更新封面：{len(covers)} 篇，dry_run={args.dry_run}", flush=True)
        for index, cover in enumerate(covers, 1):
            key = str(cover.get("key") or "")
            title = str(cover.get("title") or "")
            folder = str(cover.get("folder") or "")
            cover_file = str(cover.get("cover_file") or "")
            post = None
            try:
                post = ContentPost.objects.filter(
                    publication__source_key=key
                ).order_by("id").first()
            except Exception:
                post = None
            if post is None:
                stats["skipped"] += 1
                details.append({"key": key, "title": title, "status": "skipped", "note": "未找到对应信息公开"})
                print(f"[{index}/{len(covers)}] skip {title} | 未找到对应信息公开", flush=True)
                continue
            data = bundle.read(f"{folder}/{cover_file}")
            if data is None:
                stats["failed"] += 1
                details.append({"key": key, "title": title, "status": "failed", "note": "封面文件缺失"})
                print(f"[{index}/{len(covers)}] FAIL {title} | 封面文件缺失", flush=True)
                continue
            digest = hashlib.sha256(data).hexdigest()
            existing = MediaItem.objects.filter(
                sha256=digest, media_type="IMAGE", state="SAVED"
            ).first()
            if existing and (Path(settings.MEDIA_ROOT) / existing.storage_path).is_file():
                media = existing
            else:
                media = None
            if args.dry_run:
                stats["updated"] += 1
                details.append({"key": key, "title": title, "status": "updated", "note": "dry-run"})
                print(f"[{index}/{len(covers)}] dry-run {title} | {cover_file} {len(data)}B", flush=True)
                continue
            try:
                if media is None:
                    media = MediaService.store_stream(
                        chunks=[data],
                        media_type="IMAGE",
                        source="UPLOAD",
                        state="SAVED",
                        title=f"公众号封面：{title}"[:255],
                        original_name=cover_file[:255],
                        max_bytes=max_bytes,
                        ai_job_id=None,
                        admin_id=args.admin_id,
                    )
                publication = dict(post.publication or {})
                if publication.get("cover_media_id") == str(media.id):
                    stats["skipped"] += 1
                    details.append({"key": key, "title": title, "status": "skipped", "note": "封面未变化"})
                    print(f"[{index}/{len(covers)}] skip {title} | 封面未变化", flush=True)
                    continue
                publication["cover_media_id"] = str(media.id)
                publication.pop("cover_crop", None)
                post.publication = publication
                post.updated_by_admin_id = args.admin_id
                post.save()
                PostService._sync_media(post)
                stats["updated"] += 1
                details.append({"key": key, "title": title, "status": "updated", "note": cover_file})
                print(f"[{index}/{len(covers)}] ok {title} | {cover_file} {len(data)}B", flush=True)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                details.append(
                    {"key": key, "title": title, "status": "failed", "note": f"{type(exc).__name__}: {exc}"[:300]}
                )
                print(f"[{index}/{len(covers)}] FAIL {title} | {exc}", flush=True)

        summary = {
            "total": len(covers),
            "stats": stats,
            "elapsed_seconds": round(time.time() - started, 1),
            "details": details,
        }
        print("完成：" + json.dumps({k: v for k, v in summary.items() if k != "details"}, ensure_ascii=False))
        out = Path("/tmp/wx_cover_update_report.json") if os.name != "nt" else Path("wx_cover_update_report.json")
        out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"报告：{out}")
        return 0 if stats["failed"] == 0 else 1
    finally:
        bundle.close()


if __name__ == "__main__":
    raise SystemExit(main())
