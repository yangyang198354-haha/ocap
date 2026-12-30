from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import sys
import time
import webbrowser
from pathlib import Path
from typing import Any

from . import __version__
from .client import (
    WeChatError,
    discover_token,
    extract_token_from_text,
    fetch_article_html,
    fetch_image,
    fetch_publish_list,
    load_list_json,
    make_session,
    parse_cookie_text,
)
from .content import (
    ContentError,
    localize_images,
    parse_article,
    render_html,
    render_markdown,
    resolve_remote_images,
)
from .store import STATUS_LABELS, Manifest, clean_text, now_str

DEFAULT_OUT_DIR = "data/wx_articles"
DEFAULT_COOKIE_FILE = ".secrets/wx_mp_cookie.txt"


# ---------------------------------------------------------------------------
# 公共
# ---------------------------------------------------------------------------


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--out-dir",
        default=os.environ.get("WX_ARTICLES_DIR", DEFAULT_OUT_DIR),
        help=f"归档目录，默认 {DEFAULT_OUT_DIR}",
    )
    parser.add_argument(
        "--cookie-file",
        default=os.environ.get("WX_MP_COOKIE_FILE", DEFAULT_COOKIE_FILE),
        help=f"登录 Cookie 文件，默认 {DEFAULT_COOKIE_FILE}",
    )
    parser.add_argument("--cookie", default="", help="直接传入 Cookie 头或 cURL")
    parser.add_argument("--token", default="", help="公众号后台 token（可自动发现）")
    parser.add_argument("--delay", type=float, default=0.5, help="抓取间隔秒数")
    parser.add_argument("--timeout", type=float, default=40, help="单请求超时秒数")
    parser.add_argument("--page-size", type=int, default=20, help="列表每页条数")
    parser.add_argument("--max-pages", type=int, default=0, help="最多抓列表页数，0 为不限")


def _resolve_cookie(args: argparse.Namespace) -> str:
    if args.cookie:
        return parse_cookie_text(args.cookie)
    env_cookie = os.environ.get("WX_MP_COOKIE", "")
    if env_cookie:
        return parse_cookie_text(env_cookie)
    path = Path(args.cookie_file).expanduser()
    if path.exists():
        return parse_cookie_text(path.read_text(encoding="utf-8"))
    return ""


def _read_token_file(args: argparse.Namespace) -> str:
    token_path = Path(args.cookie_file).expanduser().with_name("wx_mp_token.txt")
    if token_path.exists():
        return token_path.read_text(encoding="utf-8").strip()
    return ""


def _resolve_token(args: argparse.Namespace, session) -> str:
    if args.token:
        return args.token
    env_token = os.environ.get("WX_MP_TOKEN", "")
    if env_token:
        return env_token
    try:
        return discover_token(session, timeout=args.timeout)
    except WeChatError:
        token = _read_token_file(args)
        if token:
            return token
        raise


def _needs_download(article: dict[str, Any], args: argparse.Namespace) -> bool:
    if getattr(args, "refresh", False) or getattr(args, "full", False):
        return True
    if article.get("status") != "downloaded":
        return True
    if getattr(args, "refresh_updated", False):
        current = article.get("source_update_time")
        downloaded = article.get("downloaded_source_update_time")
        if current not in (None, "") and str(current) != str(downloaded):
            return True
    return False


def _targets(manifest: Manifest, args: argparse.Namespace) -> list[dict[str, Any]]:
    articles = [article for article in manifest.articles if _needs_download(article, args)]
    articles.sort(key=lambda a: str(a.get("publish_time") or ""), reverse=True)
    limit = getattr(args, "limit", 0) or 0
    if limit > 0:
        articles = articles[:limit]
    return articles


# ---------------------------------------------------------------------------
# 文章写盘
# ---------------------------------------------------------------------------


def _article_header(article: dict[str, Any]) -> str:
    tags = list(
        dict.fromkeys([*(article.get("tags") or []), *(article.get("albums") or [])])
    )
    lines = [f"# {article.get('title', '')}", ""]
    for label, key in (
        ("发布时间", "publish_time"),
        ("作者", "author"),
        ("发布地点", "location"),
    ):
        value = clean_text(article.get(key))
        if value:
            lines.append(f"- {label}：{value}")
    if tags:
        lines.append(f"- 标签：{'、'.join(tags)}")
    lines.append(f"- 原文：{article.get('url', '')}")
    lines.extend(["", "---", ""])
    return "\n".join(lines)


def _write_article(
    article_dir: Path,
    article: dict[str, Any],
    content_html: str,
    content_md: str,
) -> None:
    article_dir.mkdir(parents=True, exist_ok=True)
    markdown = _article_header(article) + "\n" + content_md.lstrip("\n")
    (article_dir / "article.md").write_text(markdown, encoding="utf-8")

    title = html_lib.escape(article.get("title", ""))
    meta_parts = []
    for label, key in (
        ("发布时间", "publish_time"),
        ("作者", "author"),
        ("发布地点", "location"),
    ):
        value = clean_text(article.get(key))
        if value:
            meta_parts.append(f"{label}：{html_lib.escape(value)}")
    tags = list(
        dict.fromkeys([*(article.get("tags") or []), *(article.get("albums") or [])])
    )
    if tags:
        meta_parts.append("标签：" + html_lib.escape("、".join(tags)))
    meta_line = " ｜ ".join(meta_parts)

    document = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ margin: 0; background: #f6f6f6; color: #222; }}
article {{ max-width: 900px; margin: 24px auto; padding: 32px 24px; background: #fff; }}
h1 {{ font-size: 26px; line-height: 1.45; margin: 0 0 12px; }}
.meta {{ color: #888; font-size: 14px; line-height: 1.8; margin: 0 0 24px; }}
.content {{ font-size: 17px; line-height: 1.9; overflow-wrap: break-word; }}
.content img {{ max-width: 100%; height: auto; }}
.content table {{ border-collapse: collapse; max-width: 100%; }}
.content td, .content th {{ border: 1px solid #ddd; padding: 6px 8px; }}
.content blockquote {{ margin: 16px 0; padding: 8px 16px; border-left: 4px solid #ddd; color: #555; }}
a {{ color: #576b95; }}
</style>
</head>
<body>
<article>
<h1>{title}</h1>
<p class="meta">{meta_line}</p>
<div class="content">{content_html}</div>
</article>
</body>
</html>
"""
    (article_dir / "content.html").write_text(document, encoding="utf-8")
    metadata = dict(article)
    metadata.pop("content_hash", None)
    (article_dir / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# 下载
# ---------------------------------------------------------------------------


def _download_entries(
    manifest: Manifest, entries: list[dict[str, Any]], args: argparse.Namespace
) -> int:
    if not entries:
        print("没有需要下载的文章。")
        return 0

    public_session = make_session()
    image_session = make_session()
    total = len(entries)
    succeeded = 0
    failed = 0

    for index, article in enumerate(entries, 1):
        title = article.get("title", "(无标题)")
        print(f"[{index}/{total}] {title}")
        try:
            page_html = fetch_article_html(
                public_session, article["url"], timeout=args.timeout
            )
            parsed = parse_article(page_html, article["url"], fallback=article)
            if parsed.account and not manifest.data.get("account"):
                manifest.data["account"] = parsed.account
            folder = manifest.allocate_folder(article)
            article_dir = manifest.out_dir / folder

            if args.skip_images:
                resolve_remote_images(parsed.root)
                image_count, image_errors = 0, []
            else:
                image_count, image_errors = localize_images(
                    parsed.root,
                    article["url"],
                    article_dir / "images",
                    lambda url, referer: fetch_image(
                        image_session, url, referer, timeout=args.timeout
                    ),
                )

            content_html = render_html(parsed.root)
            content_md = render_markdown(parsed.root)

            article["title"] = parsed.title or article.get("title", "")
            article["author"] = parsed.author or article.get("author", "")
            article["account"] = parsed.account or article.get("account", "")
            article["publish_time"] = parsed.publish_time or article.get(
                "publish_time", ""
            )
            article["location"] = parsed.location or article.get("location", "")
            article["digest"] = parsed.digest or article.get("digest", "")
            article["tags"] = parsed.tags or article.get("tags", [])
            article["albums"] = parsed.albums or article.get("albums", [])
            article["image_count"] = image_count
            article["image_errors"] = image_errors
            article["content_hash"] = parsed.content_hash
            article["status"] = "downloaded"
            article["error"] = ""
            article["downloaded_at"] = now_str()
            article["downloaded_source_update_time"] = article.get("source_update_time")
            article["updated_at"] = now_str()

            _write_article(article_dir, article, content_html, content_md)
            manifest.save()
            succeeded += 1
            print(
                f"    正文 {len(content_md)} 字，图片 {image_count} 张"
                + (f"，图片失败 {len(image_errors)} 张" if image_errors else "")
            )
        except (WeChatError, ContentError, OSError, ValueError) as exc:
            failed += 1
            article["status"] = "failed"
            article["error"] = str(exc)[:500]
            article["updated_at"] = now_str()
            manifest.save()
            print(f"    失败：{exc}")
        except Exception as exc:  # noqa: BLE001 - 单篇失败不应中断整批
            failed += 1
            article["status"] = "failed"
            article["error"] = f"{type(exc).__name__}: {exc}"[:500]
            article["updated_at"] = now_str()
            manifest.save()
            print(f"    失败：{exc}")

        if index < total and args.delay:
            time.sleep(args.delay)

    print(f"完成：成功 {succeeded} 篇，失败 {failed} 篇。")
    return 0 if failed == 0 else 1


def _print_targets(entries: list[dict[str, Any]]) -> None:
    for article in entries:
        print(
            "  - {time}  {title}  [{status}]".format(
                time=article.get("publish_time", ""),
                title=article.get("title", ""),
                status=STATUS_LABELS.get(
                    article.get("status", "pending"), article.get("status", "")
                ),
            )
        )


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------


def cmd_import(args: argparse.Namespace) -> int:
    manifest = Manifest(Path(args.out_dir).expanduser().resolve()).load()
    entries = load_list_json(args.list_json)
    if not entries:
        print(f"没有从 {args.list_json} 读到文章。")
        return 1
    before = len(manifest.articles)
    for entry in entries:
        manifest.upsert(entry)
    manifest.save()
    added = len(manifest.articles) - before
    print(
        f"导入完成：源文件 {len(entries)} 篇，新增 {added} 篇，"
        f"清单共 {len(manifest.articles)} 篇。"
    )
    print(f"清单：{manifest.json_path}")
    print(f"CSV：{manifest.csv_path}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir).expanduser().resolve()
    manifest = Manifest(out_dir).load()

    seed_path = out_dir / "seed_list.json"
    if not manifest.articles and seed_path.exists():
        for entry in load_list_json(seed_path):
            manifest.upsert(entry)
        manifest.save()
        print(f"[种子] 已从 {seed_path} 导入 {len(manifest.articles)} 篇。")

    if args.list_json:
        entries = load_list_json(args.list_json)
        for entry in entries:
            manifest.upsert(entry)
        manifest.save()
        print(f"[导入] 从 {args.list_json} 导入 {len(entries)} 篇。")

    cookie = _resolve_cookie(args)
    if cookie:
        session = make_session(cookie)

        def fetch_with(token: str) -> list[dict[str, Any]]:
            return fetch_publish_list(
                session,
                token,
                page_size=max(1, args.page_size),
                max_pages=max(0, args.max_pages),
                timeout=args.timeout,
                delay=max(0.0, args.delay),
            )

        try:
            token = _resolve_token(args, session)
            try:
                entries = fetch_with(token)
            except WeChatError:
                fallback = _read_token_file(args)
                if not fallback or fallback == token:
                    raise
                print("[提示] 自动获取的 token 不可用，改用已保存 token 重试。")
                entries = fetch_with(fallback)
            for entry in entries:
                manifest.upsert(entry)
            manifest.save()
            print(f"[列表] 已从公众号后台获取 {len(entries)} 篇。")
        except WeChatError as exc:
            print(f"[警告] 列表刷新失败：{exc}")
            if not manifest.articles:
                return 2
    else:
        print(
            "[提示] 未配置公众号登录 Cookie，本次只处理本地清单。"
            "运行 `login` 后可增量抓取新文章。"
        )

    targets = _targets(manifest, args)
    if args.dry_run:
        print(f"待下载 {len(targets)} 篇（dry-run，不写文件）：")
        _print_targets(targets)
        return 0
    return _download_entries(manifest, targets, args)


def cmd_download(args: argparse.Namespace) -> int:
    manifest = Manifest(Path(args.out_dir).expanduser().resolve()).load()
    if args.key:
        entries = [a for a in manifest.articles if a.get("key") == args.key]
        if not entries:
            print(f"未找到 key={args.key}")
            return 1
    else:
        entries = [
            article
            for article in manifest.articles
            if article.get("status") in {"pending", "failed"}
        ]
        if args.all:
            entries = list(manifest.articles)
    entries.sort(key=lambda a: str(a.get("publish_time") or ""), reverse=True)
    if args.limit:
        entries = entries[: args.limit]
    if args.dry_run:
        print(f"待下载 {len(entries)} 篇（dry-run，不写文件）：")
        _print_targets(entries)
        return 0
    return _download_entries(manifest, entries, args)


def cmd_status(args: argparse.Namespace) -> int:
    manifest = Manifest(Path(args.out_dir).expanduser().resolve()).load()
    counts = {status: 0 for status in STATUS_LABELS}
    for article in manifest.articles:
        status = article.get("status") or "pending"
        counts[status] = counts.get(status, 0) + 1
    print(f"归档目录：{manifest.out_dir}")
    if manifest.data.get("account"):
        print(f"公众号：{manifest.data['account']}")
    print(f"清单文件：{manifest.json_path}")
    print(f"CSV 清单：{manifest.csv_path}")
    print(f"文章总数：{len(manifest.articles)}")
    for status, count in counts.items():
        if count:
            print(f"  {STATUS_LABELS.get(status, status)}：{count}")
    if manifest.articles:
        latest = max(manifest.articles, key=lambda a: str(a.get("publish_time") or ""))
        print(f"最新发布：{latest.get('publish_time', '')}  {latest.get('title', '')}")
    print(f"清单更新时间：{manifest.data.get('updated_at', '')}")
    return 0


def _merge_tags(existing: list[str], incoming: list[str]) -> list[str]:
    result: list[str] = []
    for value in [*(incoming or []), *(existing or [])]:
        value = clean_text(value)
        if value and value not in result:
            result.append(value)
    return result[:30]


def cmd_tags(args: argparse.Namespace) -> int:
    """只刷新文章标签（话题标签 + 合集），不重新下载正文与图片。

    列表接口的合集（albums）已在 sync 时更新；本命令逐篇打开文章页，
    补抓页面内的话题标签（hashtags/public_tag_info/标题#）与合集。
    默认只处理 tags 与 albums 均为空的已下载文章。
    """
    out_dir = Path(args.out_dir).expanduser().resolve()
    manifest = Manifest(out_dir).load()
    targets = [
        article
        for article in manifest.articles
        if article.get("status") == "downloaded" and article.get("url")
    ]
    if getattr(args, "only_key", ""):
        targets = [a for a in targets if str(a.get("key")) == args.only_key]
    elif not getattr(args, "all", False):
        targets = [
            a for a in targets
            if not (a.get("tags") or a.get("albums"))
        ]
    targets.sort(key=lambda a: str(a.get("publish_time") or ""), reverse=True)
    if args.limit:
        targets = targets[: args.limit]

    if args.dry_run:
        print(f"待刷新标签 {len(targets)} 篇（dry-run，不写文件）：")
        _print_targets(targets)
        return 0

    session = make_session()
    stats = {"updated": 0, "unchanged": 0, "failed": 0}
    for index, article in enumerate(targets, 1):
        title = article.get("title", "(无标题)")
        try:
            page_html = fetch_article_html(
                session, article["url"], timeout=args.timeout
            )
            parsed = parse_article(page_html, article["url"], fallback=article)
            old_tags = list(article.get("tags") or [])
            old_albums = list(article.get("albums") or [])
            tags = _merge_tags(old_tags, parsed.tags)
            # parse_article 的 albums 已包含列表接口回传的现有合集。
            albums = _merge_tags(old_albums, parsed.albums)
            changed = tags != old_tags or albums != old_albums

            article["tags"] = tags
            article["albums"] = albums
            article["updated_at"] = now_str()
            manifest.save()

            article_dir = out_dir / str(article.get("folder") or "")
            meta_path = article_dir / "metadata.json"
            if meta_path.is_file():
                try:
                    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    metadata = {}
                metadata["tags"] = tags
                metadata["albums"] = albums
                meta_path.write_text(
                    json.dumps(metadata, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )

            md_path = article_dir / "article.md"
            if md_path.is_file() and changed:
                text = md_path.read_text(encoding="utf-8")
                if "\n---\n" in text:
                    _, body = text.split("\n---\n", 1)
                    md_path.write_text(
                        _article_header(article) + "\n---\n" + body,
                        encoding="utf-8",
                    )

            if changed:
                stats["updated"] += 1
                print(
                    f"[{index}/{len(targets)}] 新增标签 {tags or albums} | {title}",
                    flush=True,
                )
            else:
                stats["unchanged"] += 1
                print(f"[{index}/{len(targets)}] 无变化 | {title}", flush=True)
        except (WeChatError, ContentError, OSError, ValueError) as exc:
            stats["failed"] += 1
            print(f"[{index}/{len(targets)}] 失败：{exc} | {title}", flush=True)
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            print(
                f"[{index}/{len(targets)}] 失败：{type(exc).__name__}: {exc} | {title}",
                flush=True,
            )
        if args.delay and index < len(targets):
            time.sleep(args.delay)

    print("完成：" + json.dumps(stats, ensure_ascii=False))
    return 0 if stats["failed"] == 0 else 1


def cmd_login(args: argparse.Namespace) -> int:
    cookie_path = Path(args.cookie_file).expanduser()
    if not args.no_browser:
        try:
            webbrowser.open("https://mp.weixin.qq.com/")
        except Exception:
            pass

    print(
        "\n请按下面步骤获取登录 Cookie：\n"
        "  1. 在浏览器中扫码登录「枫和苑Publish」公众号后台；\n"
        "  2. 打开「内容管理 → 已发表」，按 F12 → Network；\n"
        "  3. 找到 appmsgpublish 请求，右键 → Copy → Copy as cURL，"
        "或复制请求头里的 Cookie；\n"
        "  4. 粘贴到下面，输入空行结束。\n"
    )
    lines: list[str] = []
    while True:
        try:
            line = sys.stdin.readline()
        except KeyboardInterrupt:
            print("\n已取消。")
            return 130
        if not line:
            break
        if not line.strip() and lines:
            break
        lines.append(line.rstrip("\n"))
    text = "\n".join(lines).strip()
    if not text:
        print("没有读到内容，已取消。")
        return 1

    cookie = parse_cookie_text(text)
    if not cookie or "=" not in cookie:
        print("没有解析出有效 Cookie。")
        return 1

    cookie_path.parent.mkdir(parents=True, exist_ok=True)
    cookie_path.write_text(cookie, encoding="utf-8")
    try:
        os.chmod(cookie_path, 0o600)
    except OSError:
        pass
    print(f"Cookie 已保存：{cookie_path}")

    token = extract_token_from_text(text)
    if token:
        token_path = cookie_path.with_name("wx_mp_token.txt")
        token_path.write_text(token, encoding="utf-8")
        try:
            os.chmod(token_path, 0o600)
        except OSError:
            pass
        print(f"Token 已保存：{token_path}")

    session = make_session(cookie)
    try:
        token = token or _resolve_token(args, session)
        entries = fetch_publish_list(
            session,
            token,
            page_size=1,
            max_pages=1,
            timeout=args.timeout,
            delay=0,
            progress=False,
        )
        print(f"验证成功，能读取已发表列表（本次取样 {len(entries)} 篇）。")
    except WeChatError as exc:
        print(f"[警告] Cookie 已保存，但验证失败：{exc}")
        print("可以稍后运行 `sync` 重试；若 token 获取失败，可手动传 --token。")
        return 0
    return 0


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wx_articles",
        description="枫和苑公众号文章归档：清单、正文、图片与增量刷新。",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    sync = subparsers.add_parser("sync", help="抓取列表并下载新增/待下载文章")
    _add_common_options(sync)
    sync.add_argument("--list-json", default="", help="额外导入一个文章列表 JSON")
    sync.add_argument("--full", action="store_true", help="重新下载清单中的全部文章")
    sync.add_argument("--refresh", action="store_true", help="重新下载已有文章")
    sync.add_argument(
        "--refresh-updated",
        action="store_true",
        help="仅重新下载后台更新时间发生变化的文章",
    )
    sync.add_argument("--limit", type=int, default=0, help="本次最多下载 N 篇")
    sync.add_argument("--skip-images", action="store_true", help="只保存正文，不下载图片")
    sync.add_argument("--dry-run", action="store_true", help="只列出待处理文章，不写文件")
    sync.set_defaults(func=cmd_sync)

    import_cmd = subparsers.add_parser("import", help="导入已有文章列表 JSON")
    _add_common_options(import_cmd)
    import_cmd.add_argument("--list-json", required=True, help="文章列表 JSON 路径")
    import_cmd.set_defaults(func=cmd_import)

    download = subparsers.add_parser("download", help="从本地清单下载正文与图片")
    _add_common_options(download)
    download.add_argument("--key", default="", help="只下载指定 key 的文章")
    download.add_argument("--all", action="store_true", help="下载清单中的全部文章")
    download.add_argument("--limit", type=int, default=0, help="本次最多下载 N 篇")
    download.add_argument("--skip-images", action="store_true", help="只保存正文，不下载图片")
    download.add_argument("--dry-run", action="store_true", help="只列出待处理文章，不写文件")
    download.set_defaults(func=cmd_download)

    status = subparsers.add_parser("status", help="查看清单状态")
    _add_common_options(status)
    status.set_defaults(func=cmd_status)

    tags_cmd = subparsers.add_parser(
        "tags", help="逐篇刷新文章标签（话题标签/合集），不重新下载图片"
    )
    _add_common_options(tags_cmd)
    tags_cmd.add_argument("--only-key", default="", help="只处理指定 key 的文章")
    tags_cmd.add_argument("--all", action="store_true", help="处理全部已下载文章")
    tags_cmd.add_argument("--limit", type=int, default=0, help="本次最多处理 N 篇")
    tags_cmd.add_argument("--dry-run", action="store_true", help="只列出目标，不写文件")
    tags_cmd.set_defaults(func=cmd_tags)

    login = subparsers.add_parser("login", help="保存公众号后台登录 Cookie")
    _add_common_options(login)
    login.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    login.set_defaults(func=cmd_login)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print("\n已中断；已完成的文章和清单进度已保存。")
        return 130
    except WeChatError as exc:
        print(f"[错误] {exc}")
        return 1
    except Exception as exc:  # noqa: BLE001 - CLI 顶层兜底
        print(f"[错误] {type(exc).__name__}: {exc}")
        return 1
