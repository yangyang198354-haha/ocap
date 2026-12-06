from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests

from .content import TZ_CN
from .store import clean_text, make_key, normalize_url, to_int

API_BASE = "https://mp.weixin.qq.com"
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

COMMON_HEADERS = {
    "User-Agent": DEFAULT_UA,
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


class WeChatError(RuntimeError):
    pass


def make_session(cookie_header: str = "") -> requests.Session:
    session = requests.Session()
    session.headers.update(COMMON_HEADERS)
    if cookie_header:
        session.headers["Cookie"] = cookie_header
    return session


# ---------------------------------------------------------------------------
# Cookie / Token
# ---------------------------------------------------------------------------


def parse_cookie_text(text: str) -> str:
    """兼容 Cookie 头、cURL、浏览器导出的 JSON / Netscape cookies.txt。"""
    value = (text or "").strip()
    if not value:
        return ""

    if "curl " in value.lower():
        # Chrome「Copy as cURL (cmd)」会用 ^ 转义引号和换行
        value = re.sub(r"\^(?=[\"'\r\n])", "", value)
        match = re.search(
            r"-H\s+['\"]Cookie:\s*(.*?)['\"]", value, re.I | re.S
        )
        if not match:
            match = re.search(
                r"(?:--cookie|-b)\s+['\"](.*?)['\"]", value, re.I | re.S
            )
        if match:
            value = match.group(1)

    if re.match(r"(?i)^cookie\s*:", value):
        value = value.split(":", 1)[1]

    if value.lstrip().startswith(("{", "[")):
        try:
            parsed = json.loads(value)
            pairs: list[str] = []
            if isinstance(parsed, dict):
                pairs = [f"{key}={val}" for key, val in parsed.items()]
            elif isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict) and item.get("name"):
                        pairs.append(f"{item['name']}={item.get('value', '')}")
            if pairs:
                return "; ".join(pairs)
        except json.JSONDecodeError:
            pass

    lines = [line for line in value.splitlines() if line.strip()]
    if lines and sum(line.count("\t") >= 6 for line in lines) >= 1:
        pairs = []
        for line in lines:
            if line.startswith("#HttpOnly_"):
                line = line[len("#HttpOnly_") :]
            elif line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 7:
                pairs.append(f"{parts[5]}={parts[6]}")
        if pairs:
            return "; ".join(pairs)

    cookie = " ".join(line.strip() for line in lines)
    return re.sub(r"\s*;\s*", "; ", cookie).strip().strip(";")


def extract_token_from_text(text: str) -> str:
    value = text or ""
    for pattern in [
        r"[?&]token=(\d{5,12})",
        r"var\s+token\s*=\s*['\"](\d{5,12})",
        r'"token"\s*:\s*"(\d{5,12})"',
        r"\btoken\s*[:=]\s*['\"](\d{5,12})",
    ]:
        match = re.search(pattern, value, re.I)
        if match:
            return match.group(1)
    return ""


def discover_token(session: requests.Session, timeout: float = 30) -> str:
    urls = [
        f"{API_BASE}/cgi-bin/home?t=home/index&lang=zh_CN",
        f"{API_BASE}/",
    ]
    for url in urls:
        try:
            response = session.get(url, timeout=timeout, allow_redirects=True)
        except requests.RequestException as exc:
            raise WeChatError(f"访问公众号后台失败：{exc}") from exc

        match = re.search(r"[?&]token=(\d{5,12})", response.url)
        if match:
            return match.group(1)
        token = extract_token_from_text(response.text)
        if token:
            return token

    raise WeChatError(
        "无法自动获取公众号后台 token。请确认 Cookie 有效，或在浏览器中打开"
        "「内容管理 → 已发表」，从 appmsgpublish 请求 URL 中复制 token，"
        "通过 --token 传入。"
    )


# ---------------------------------------------------------------------------
# 已发表列表
# ---------------------------------------------------------------------------


def _api_variants() -> list[dict[str, str]]:
    return [
        {
            "sub": "list",
            "search_field": "null",
            "query": "",
            "type": "101_1_102_103",
            "show_type": "",
            "free_publish_type": "1_102_103",
            "sub_action": "list_ex",
            "search_card": "0",
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        },
        {
            "sub": "list",
            "begin": "0",
            "count": "20",
            "token": "",
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        },
        {
            "sub": "list",
            "search_field": "null",
            "query": "",
            "type": "101_1",
            "free_publish_type": "1",
            "sub_action": "list_ex",
            "lang": "zh_CN",
            "f": "json",
            "ajax": "1",
        },
    ]


def _request_publish_page(
    session: requests.Session,
    token: str,
    params: dict[str, str],
    begin: int,
    count: int,
    timeout: float,
) -> tuple[dict[str, Any], str]:
    query = dict(params)
    query.update({"begin": str(begin), "count": str(count), "token": token})
    headers = {
        "X-Requested-With": "XMLHttpRequest",
        "Referer": (
            f"{API_BASE}/cgi-bin/appmsgpublish?sub=list&begin={begin}"
            f"&count={count}&token={token}&lang=zh_CN"
        ),
    }
    try:
        response = session.get(
            f"{API_BASE}/cgi-bin/appmsgpublish",
            params=query,
            headers=headers,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise WeChatError(f"请求已发表列表失败：{exc}") from exc

    body = response.text.lstrip()
    if body.startswith("<"):
        raise WeChatError("公众号后台登录态已失效，请重新运行 login 更新 Cookie。")
    try:
        data = response.json()
    except ValueError as exc:
        raise WeChatError(
            f"已发表列表返回非 JSON（HTTP {response.status_code}）。"
            "请重新登录或检查 Cookie。"
        ) from exc
    return data, response.text


def _decode_nested(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _extract_publish_items(data: dict[str, Any]) -> tuple[list[dict[str, Any]], int | None]:
    page = _decode_nested(data.get("publish_page"))
    if not isinstance(page, dict):
        page = {}
    publish_list = page.get("publish_list") or data.get("publish_list") or []
    total = to_int(page.get("total_count")) or to_int(data.get("total_count"))

    raw_items: list[dict[str, Any]] = []
    for publish in publish_list:
        if not isinstance(publish, dict):
            continue
        info = _decode_nested(publish.get("publish_info"))
        if not isinstance(info, dict):
            info = {}
        candidates = (
            info.get("appmsgex")
            or info.get("app_msg_list")
            or info.get("msg_data")
            or publish.get("appmsgex")
            or []
        )
        if isinstance(candidates, dict):
            candidates = candidates.get("item") or candidates.get("list") or []
        if not isinstance(candidates, list):
            continue
        for raw in candidates:
            if isinstance(raw, dict):
                raw_items.append(raw)

    if not raw_items:
        for key in ("app_msg_list", "appmsgex", "list"):
            value = data.get(key)
            if isinstance(value, list):
                raw_items.extend(item for item in value if isinstance(item, dict))
                break
    return raw_items, total


def _format_timestamp(value: Any) -> str:
    if value is None or value == "":
        return ""
    text = clean_text(value)
    date_match = re.match(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})", text)
    if date_match:
        return f"{date_match.group(1)} {date_match.group(2)}"
    try:
        stamp = int(value)
    except (TypeError, ValueError):
        return text
    if stamp > 10**12:
        stamp //= 1000
    try:
        return datetime.fromtimestamp(stamp, TZ_CN).strftime("%Y-%m-%d %H:%M")
    except (ValueError, OSError, OverflowError):
        return text


def _normalize_albums(raw: Any) -> list[str]:
    result: list[str] = []
    raw = _decode_nested(raw)
    if not isinstance(raw, list):
        return result
    for item in raw:
        if isinstance(item, dict):
            title = item.get("title") or item.get("name") or item.get("album_name")
            if title:
                result.append(clean_text(title))
        elif isinstance(item, str):
            result.append(clean_text(item))
    return list(dict.fromkeys(value for value in result if value))


def normalize_list_item(
    raw: dict[str, Any], fallback_time: Any = None
) -> dict[str, Any] | None:
    title = clean_text(raw.get("title") or raw.get("name"))
    link = raw.get("link") or raw.get("content_url") or raw.get("url") or ""
    link = normalize_url(link)
    if link.startswith("/"):
        link = urljoin(API_BASE, link)
    if not title or not link:
        return None

    update_time = raw.get("update_time") or raw.get("create_time") or fallback_time
    publish_time = _format_timestamp(update_time)
    source_update_time = to_int(update_time)
    albums = _normalize_albums(
        raw.get("appmsg_album_infos") or raw.get("album_infos")
    )

    return {
        "key": make_key(link, title, publish_time),
        "title": title,
        "publish_time": publish_time,
        "digest": clean_text(raw.get("digest") or raw.get("description")),
        "author": clean_text(raw.get("author_name") or raw.get("author")),
        "albums": albums,
        "url": link,
        "read_num": to_int(raw.get("read_num")),
        "like_num": to_int(raw.get("like_num")),
        "share_num": to_int(raw.get("share_num")),
        "recommend_num": to_int(raw.get("recommend_num")),
        "comment_num": to_int(raw.get("comment_num")),
        "source": "api",
        "source_update_time": source_update_time,
    }


def fetch_publish_list(
    session: requests.Session,
    token: str,
    page_size: int = 20,
    max_pages: int = 0,
    timeout: float = 40,
    delay: float = 0.4,
    progress: bool = True,
) -> list[dict[str, Any]]:
    variants = _api_variants()
    chosen: dict[str, str] | None = None
    articles: dict[str, dict[str, Any]] = {}
    total: int | None = None
    begin = 0
    page = 0
    stagnant = 0
    last_error: Exception | None = None

    while True:
        data = None
        raw_items: list[dict[str, Any]] = []
        current_total: int | None = None
        success = False

        for variant in variants if chosen is None else [chosen]:
            try:
                data, _ = _request_publish_page(
                    session, token, variant, begin, page_size, timeout
                )
                ret = to_int((data.get("base_resp") or {}).get("ret"))
                if ret not in (None, 0):
                    raise WeChatError(
                        "已发表列表接口返回错误：ret={} errmsg={}".format(
                            ret, (data.get("base_resp") or {}).get("err_msg", "")
                        )
                    )
                raw_items, current_total = _extract_publish_items(data)
                success = True
                if chosen is None:
                    if raw_items or (current_total or 0) > 0 or begin > 0:
                        chosen = variant
                    elif variant is variants[-1]:
                        chosen = variant
                if raw_items or current_total:
                    break
            except WeChatError as exc:
                last_error = exc
                continue

        if not success:
            raise last_error or WeChatError("无法获取已发表列表。")
        if chosen is None:
            chosen = variants[0]

        if total is None:
            total = current_total
        before = len(articles)
        for raw in raw_items:
            item = normalize_list_item(raw)
            if item:
                articles[item["key"]] = item
        stagnant = stagnant + 1 if len(articles) == before else 0

        page += 1
        if progress:
            print(
                f"  列表第 {page} 页，新增 {len(raw_items)} 条，累计 {len(articles)} 篇"
            )

        # publish_list 以一次发布为单位，可能包含多篇图文
        page_block = _decode_nested(data.get("publish_page"))
        publish_count = 0
        if isinstance(page_block, dict):
            publish_count = len(page_block.get("publish_list") or [])
        if publish_count == 0:
            publish_count = len(raw_items)
        begin += publish_count

        if not raw_items:
            break
        if total is not None and begin >= total:
            break
        if max_pages and page >= max_pages:
            break
        if stagnant >= 3:
            break
        if page >= 1000:
            break
        if delay:
            time.sleep(delay)

    return sorted(
        articles.values(), key=lambda item: item.get("publish_time", ""), reverse=True
    )


# ---------------------------------------------------------------------------
# 种子清单
# ---------------------------------------------------------------------------


def _normalize_seed_item(raw: dict[str, Any]) -> dict[str, Any] | None:
    title = clean_text(raw.get("title"))
    url = normalize_url(raw.get("url") or raw.get("link"))
    if not title or not url:
        return normalize_list_item(raw)
    publish_time = _format_timestamp(raw.get("publish_time"))
    return {
        "key": raw.get("key") or make_key(url, title, publish_time),
        "title": title,
        "publish_time": publish_time,
        "digest": clean_text(raw.get("digest")),
        "author": clean_text(raw.get("author")),
        "location": clean_text(raw.get("location")),
        "tags": raw.get("tags") or [],
        "albums": raw.get("albums") or [],
        "url": url,
        "read_num": to_int(raw.get("read_num")),
        "like_num": to_int(raw.get("like_num")),
        "share_num": to_int(raw.get("share_num")),
        "recommend_num": to_int(raw.get("recommend_num")),
        "comment_num": to_int(raw.get("comment_num")),
        "source": raw.get("source") or "seed",
        "source_update_time": to_int(raw.get("source_update_time")),
    }


def load_list_json(path: str | Path) -> list[dict[str, Any]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    candidates: list[dict[str, Any]] = []

    if isinstance(raw, list):
        candidates = [item for item in raw if isinstance(item, dict)]
    elif isinstance(raw, dict):
        if isinstance(raw.get("articles"), list):
            candidates = [item for item in raw["articles"] if isinstance(item, dict)]
        elif raw.get("publish_page") or raw.get("publish_list"):
            items, _ = _extract_publish_items(raw)
            candidates = items
        elif isinstance(raw.get("app_msg_list"), list):
            candidates = [item for item in raw["app_msg_list"] if isinstance(item, dict)]
        elif isinstance(raw.get("list"), list):
            candidates = [item for item in raw["list"] if isinstance(item, dict)]

    result: list[dict[str, Any]] = []
    for item in candidates:
        normalized = _normalize_seed_item(item)
        if normalized:
            result.append(normalized)
    return result


# ---------------------------------------------------------------------------
# 文章与图片
# ---------------------------------------------------------------------------


def fetch_article_html(
    session: requests.Session, url: str, timeout: float = 40
) -> str:
    try:
        response = session.get(
            url,
            headers={"Referer": "https://mp.weixin.qq.com/"},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise WeChatError(f"文章请求失败：{exc}") from exc

    if response.status_code != 200:
        raise WeChatError(f"文章请求失败：HTTP {response.status_code}")
    response.encoding = "utf-8"
    text = response.text
    if "环境异常" in text and ("完成验证" in text or "去验证" in text):
        raise WeChatError("微信返回环境异常验证页，请稍后重试或降低抓取频率。")
    if "该内容已被发布者删除" in text:
        raise WeChatError("文章已被发布者删除。")
    if "此内容因违规无法查看" in text:
        raise WeChatError("文章因违规无法查看。")
    if not text.strip():
        raise WeChatError("文章页面为空。")
    return text


def fetch_image(
    session: requests.Session,
    url: str,
    referer: str,
    timeout: float = 60,
) -> tuple[bytes, str]:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = session.get(
                url,
                headers={
                    "Referer": referer,
                    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                },
                timeout=timeout,
            )
            content_type = response.headers.get("Content-Type", "")
            lowered = content_type.lower()
            if response.status_code == 200 and (
                lowered.startswith("image/")
                or lowered.startswith("application/octet-stream")
            ):
                return response.content, content_type
            if response.status_code == 200 and not lowered.startswith("text/html"):
                return response.content, content_type
            last_error = WeChatError(
                f"图片下载失败：HTTP {response.status_code} {content_type}"
            )
        except requests.RequestException as exc:
            last_error = exc
        if attempt < 2:
            time.sleep(1.0 + attempt)
    raise WeChatError(str(last_error) if last_error else "图片下载失败。")
