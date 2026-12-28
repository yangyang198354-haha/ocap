"""只使用后台公众号凭据读取已发布图文，不使用浏览器会话。"""
import hashlib
import io
import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests
from PIL import Image

from .conf import ContentSettings
from .media import MediaService
from .models import MediaItem
from .wechat_token import WechatTokenService
from .wx_html import BLOCK_TAGS, clean_tree, iter_nodes, normalize_image_url, parse_fragment, resolve_remote_images


class SyncError(Exception):
    """仅使用可公开到管理日志的固定错误信息。"""


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class PublishedFeed:
    def __init__(self, account, credentials):
        self.account = account
        self.credentials = credentials
        self.token = WechatTokenService.get_token(account.pk, credentials)

    def call(self, operation, **payload):
        for attempt in range(2):
            try:
                response = requests.post("https://api.weixin.qq.com/cgi-bin/freepublish/" + operation,
                                         params={"access_token": self.token}, json=payload,
                                         timeout=(5, 35), allow_redirects=False)
                response.raise_for_status()
                result = json.loads(response.content)
            except (requests.RequestException, ValueError):
                raise SyncError("微信请求失败，请检查网络及接口状态") from None
            if not isinstance(result, dict):
                raise SyncError("微信响应格式异常")
            code = int(result.get("errcode", 0))
            if not code:
                return result
            if not attempt and code in (40001, 40014, 42001):
                self.token = WechatTokenService.get_token(self.account.pk, self.credentials,
                                                          force=True, stale_token=self.token)
                continue
            raise SyncError(f"微信错误 {code}，请检查发布接口权限、IP 白名单及额度")

    def catalog(self, check):
        # 只分页读取目录，不把翻页漂移或残缺响应解释为撤回。
        result = {}
        total = None
        while total is None or len(result) < total:
            check()
            page = self.call("batchget", offset=len(result), count=20, no_content=1)
            items = page.get("item")
            if total is None:
                total = page.get("total_count")
            if (type(total) is not int or total < 0 or page.get("total_count") != total
                    or not isinstance(items, list) or len(items) != page.get("item_count")
                    or (not items and total) or len(result) + len(items) > total):
                raise SyncError("发布目录数量异常，本轮不处理撤回")
            for item in items:
                key = item.get("article_id")
                content = item.get("content") or {}
                rows = content.get("news_item")
                if (not isinstance(key, str) or not key or len(key) > 160 or key in result
                        or not isinstance(rows, list) or not rows
                        or any(not isinstance(row, dict) or not (row.get("title") or row.get("is_deleted") in (1, "1"))
                               for row in rows)):
                    raise SyncError("发布目录重复或不完整，本轮不处理撤回")
                stamp = content.get("create_time") or item.get("create_time")
                changed = content.get("update_time") or item.get("update_time")
                if not stamp:
                    raise SyncError("缺少原始发布时间")
                result[key] = (datetime.fromtimestamp(int(stamp), timezone.utc), changed, rows)
        return result

    def details(self, key, rows):
        content = self.call("getarticle", article_id=key)
        news = content.get("news_item") or content.get("content", {}).get("news_item")
        if not isinstance(news, list) or len(news) != len(rows):
            raise SyncError("图文数量变化，稍后重试")
        return news


def image_id(url, admin_id, created, cache):
    url = normalize_image_url(url)
    if url in cache:
        return cache[url]
    parsed = urlsplit(url)
    if (parsed.scheme not in ("https", "http") or parsed.netloc not in
            {"mmbiz.qpic.cn", "mmbiz.qlogo.cn", "mmbiz.qpic.com", "wx.qlogo.cn"}):
        raise SyncError("图片不在微信素材域名范围")
    limit = int(ContentSettings.get("content.media.image_max_bytes"))
    raw = b"".join(MediaService.fetch_remote(parsed._replace(scheme="https").geturl(),
                                             max_bytes=limit, timeout_seconds=20))
    with Image.open(io.BytesIO(raw)) as im:
        if im.width * im.height > 20000000 or getattr(im, "is_animated", False):
            raise SyncError("含超大或动态图片，需人工处理")
        im.load()
        ext = {"JPEG": "jpg", "PNG": "png"}.get(im.format)
        if not ext:
            output = io.BytesIO()
            im.convert("RGBA").save(output, "PNG")
            raw, ext = output.getvalue(), "png"
    existing = MediaItem.objects.filter(media_type="IMAGE", state="SAVED",
                                        sha256=hashlib.sha256(raw).hexdigest()).first()
    if not existing:
        existing = MediaService.store_stream(chunks=[raw], media_type="IMAGE", source="UPLOAD", state="SAVED",
            title="公众号图片", original_name="wechat." + ext, max_bytes=limit, ai_job_id=None, admin_id=admin_id)
        created.append(existing)
    cache[url] = str(existing.pk)
    return cache[url]


def article_doc(html, resolve):
    root = parse_fragment(html)
    if any(n.tag in {"video", "audio", "iframe", "mpvoice", "mpvideo", "mp-common-videosnap"}
           for n in iter_nodes(root)):
        raise SyncError("含不支持的音视频或嵌入内容，需人工处理")
    if any(n.tag == "img" and not (n.attrs.get("data-src") or n.attrs.get("src") or "").startswith(
            ("https://", "http://", "//")) for n in iter_nodes(root)):
        raise SyncError("正文含无法读取的图片，已保留原文")
    clean_tree(root)
    resolve_remote_images(root)
    blocks, line = [], []

    def flush():
        if line:
            blocks.append({"type": "paragraph", "content": line.copy()})
            line.clear()

    def visit(node, marks=()):
        tag = node.tag
        if tag == "#removed":
            return
        if node.text is not None:
            if node.text.strip() or (line and node.text == " "):
                line.append({"type": "text", "text": node.text, "marks": list(marks)})
            return
        if tag in BLOCK_TAGS or tag in ("br", "img"):
            flush()
        if tag == "img":
            blocks.append({"type": "image", "attrs": {"mediaId": resolve(node.attrs["src"]),
                                                       "alt": node.attrs.get("alt", "")}})
            return
        if tag in ("b", "strong"):
            marks += ({"type": "bold"},)
        if tag in ("i", "em"):
            marks += ({"type": "italic"},)
        if tag == "a" and node.attrs.get("href", "").startswith("https://"):
            marks += ({"type": "link", "attrs": {"href": node.attrs["href"]}},)
        for child in node.children:
            visit(child, marks)
        if tag in BLOCK_TAGS:
            flush()

    visit(root)
    flush()
    return {"type": "doc", "content": blocks}
