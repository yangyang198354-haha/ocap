from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Iterator
from urllib.parse import parse_qs, urlparse

TZ_CN = timezone(timedelta(hours=8))

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}

DROP_TAGS = {
    "script",
    "style",
    "noscript",
    "iframe",
    "video",
    "audio",
    "object",
    "embed",
    "form",
    "input",
    "button",
    "textarea",
    "select",
}

BLOCK_TAGS = {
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
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "blockquote",
    "pre",
    "ul",
    "ol",
    "li",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "td",
    "th",
    "hr",
    "dl",
    "dt",
    "dd",
}


class ContentError(RuntimeError):
    pass


class Node:
    __slots__ = ("tag", "attrs", "children", "text")

    def __init__(
        self,
        tag: str | None = None,
        attrs: dict[str, str] | None = None,
        text: str | None = None,
    ):
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list[Node] = []
        self.text = text

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        if self.text is not None:
            return f"<text {self.text[:20]!r}>"
        return f"<{self.tag} {self.attrs}>"


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node(tag="#document")
        self.stack: list[Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        node = Node(tag=tag, attrs={k.lower(): (v or "") for k, v in attrs})
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        tag = tag.lower()
        node = Node(tag=tag, attrs={k.lower(): (v or "") for k, v in attrs})
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if data:
            self.stack[-1].children.append(Node(text=data))


def parse_fragment(fragment: str) -> Node:
    builder = _TreeBuilder()
    builder.feed(fragment)
    builder.close()
    return builder.root


def iter_nodes(node: Node) -> Iterator[Node]:
    yield node
    for child in node.children:
        yield from iter_nodes(child)


def serialize(node: Node) -> str:
    if node.tag == "#removed":
        return ""
    if node.text is not None:
        return _escape_text(node.text)
    if node.tag is None:
        return "".join(serialize(child) for child in node.children)
    if node.tag == "#document":
        return "".join(serialize(child) for child in node.children)
    attrs = "".join(
        f' {key}="{_escape_attr(value)}"'
        for key, value in node.attrs.items()
        if value is not None
    )
    if node.tag in VOID_TAGS:
        return f"<{node.tag}{attrs}>"
    return f"<{node.tag}{attrs}>" + "".join(serialize(c) for c in node.children) + f"</{node.tag}>"


def render_html(root: Node) -> str:
    return "".join(serialize(child) for child in root.children).strip()


def _escape_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _escape_attr(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


# ---------------------------------------------------------------------------
# 页面元数据
# ---------------------------------------------------------------------------


def _js_unescape(value: str) -> str:
    def repl(match: re.Match[str]) -> str:
        esc = match.group(1)
        if esc.startswith("x") and len(esc) == 3:
            return chr(int(esc[1:], 16))
        if esc.startswith("u") and len(esc) == 5:
            return chr(int(esc[1:], 16))
        return {
            "n": "\n",
            "r": "\r",
            "t": "\t",
            "b": "\b",
            "f": "\f",
            "v": "\v",
            "0": "\0",
            "\\": "\\",
            "'": "'",
            '"': '"',
        }.get(esc, esc)

    return re.sub(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|.)", repl, value, flags=re.S)


def _clean_value(value: str, collapse: bool = True) -> str:
    value = html.unescape(value or "")
    value = _js_unescape(value)
    if collapse:
        value = re.sub(r"\s+", " ", value)
    return value.strip()


def _meta_content(page_html: str, name: str) -> str:
    target = name.lower()
    for tag_match in re.finditer(r"<meta\b[^>]*>", page_html, re.I):
        tag = tag_match.group(0)
        attrs: dict[str, str] = {}
        for attr in re.finditer(r"([\w:-]+)\s*=\s*([\"'])(.*?)\2", tag, re.S):
            attrs[attr.group(1).lower()] = attr.group(3)
        if (
            attrs.get("property", "").lower() == target
            or attrs.get("name", "").lower() == target
        ):
            value = _clean_value(attrs.get("content", ""))
            if value:
                return value
    return ""


def _js_assignment(page_html: str, key: str) -> str:
    pattern = rf"(?<![\w.]){re.escape(key)}\s*=\s*(['\"])(.*?)\1"
    match = re.search(pattern, page_html, re.S)
    if match:
        return _clean_value(match.group(2))
    return ""


def _brace_block(text: str, open_index: int) -> str | None:
    """从 open_index 处的 { 开始，返回配对的 {...} 内部文本。"""
    if open_index < 0 or open_index >= len(text) or text[open_index] != "{":
        return None
    depth = 0
    quote: str | None = None
    escaped = False
    for index in range(open_index, len(text)):
        char = text[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in "'\"":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[open_index + 1 : index]
    return None


def _object_blocks(page_html: str, key: str) -> Iterator[str]:
    for match in re.finditer(rf"\b{re.escape(key)}\s*[=:]\s*\{{", page_html):
        block = _brace_block(page_html, match.end() - 1)
        if block:
            yield block


def _bracket_block(text: str, open_index: int) -> str | None:
    if open_index < 0 or open_index >= len(text) or text[open_index] != "[":
        return None
    depth = 0
    quote: str | None = None
    escaped = False
    for index in range(open_index, len(text)):
        char = text[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            continue
        if char in "'\"":
            quote = char
        elif char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return text[open_index + 1 : index]
    return None


def extract_picture_images(page_html: str) -> list[str]:
    """图片帖（page_share_img）的正文是一组图片，而非 HTML 富文本。"""
    for match in re.finditer(r"picture_page_info_list\s*:\s*\[", page_html):
        block = _bracket_block(page_html, match.end() - 1)
        if not block:
            continue
        urls = [
            _clean_value(value)
            for value in re.findall(r"cdn_url\s*:\s*['\"]([^'\"]+)['\"]", block)
        ]
        urls = [
            normalize_image_url(url)
            for url in urls
            if url and "mmbiz" in url
        ]
        result = list(dict.fromkeys(urls))
        if result:
            return result
    return []


def _picture_content_html(urls: list[str]) -> str:
    parts = []
    for url in urls:
        escaped = html.escape(url, quote=True)
        parts.append(
            f'<p style="text-align: center;"><img src="{escaped}" '
            f'data-src="{escaped}" alt=""></p>'
        )
    return "".join(parts)


def _extract_publish_time(page_html: str, fallback: str = "") -> str:
    for pattern in [
        r"create_time\s*:\s*['\"](\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?)['\"]",
        r"create_time\s*=\s*['\"]?(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(?::\d{2})?)",
    ]:
        match = re.search(pattern, page_html)
        if match:
            value = match.group(1).replace("T", " ")
            return value[:16]

    timestamp_patterns = [
        r"var\s+create_time\s*=\s*['\"]?(\d{9,11})",
        r"var\s+ct\s*=\s*['\"]?(\d{9,11})",
        r"ori_create_time\s*:\s*['\"]?(\d{9,11})",
        r"create_timestamp\s*:\s*['\"]?(\d{9,11})",
        r"\bct\s*=\s*[^;\n]{0,100}?['\"](\d{9,11})['\"]",
    ]
    for pattern in timestamp_patterns:
        match = re.search(pattern, page_html)
        if match:
            try:
                stamp = int(match.group(1))
                return datetime.fromtimestamp(stamp, TZ_CN).strftime("%Y-%m-%d %H:%M")
            except (ValueError, OSError, OverflowError):
                continue
    return _clean_value(fallback)


def _extract_location(page_html: str) -> str:
    keys = {
        "countryName",
        "provinceName",
        "cityName",
        "country_name",
        "province_name",
        "city_name",
    }
    candidates: list[tuple[dict[str, str], bool]] = []
    for key in ("ip_wording", "ipConfig"):
        for block in _object_blocks(page_html, key):
            values: dict[str, str] = {}
            for match in re.finditer(
                r"(countryName|provinceName|cityName|country_name|province_name|city_name)"
                r"\s*:\s*['\"]([^'\"]*)['\"]",
                block,
            ):
                values[match.group(1)] = _clean_value(match.group(2))
            if any(name in values for name in keys):
                camel = any(
                    name in values
                    for name in ("countryName", "provinceName", "cityName")
                )
                candidates.append((values, camel))

    # 文章自身的 ip_wording 使用 camelCase，优先于页面渲染配置里的 snake_case
    ordered = [values for values, camel in candidates if camel] + [
        values for values, camel in candidates if not camel
    ]
    for values in ordered:
        country = values.get("countryName") or values.get("country_name") or ""
        province = values.get("provinceName") or values.get("province_name") or ""
        city = values.get("cityName") or values.get("city_name") or ""
        if province:
            if country and country != "中国":
                return f"{country}·{province}"
            if city and city != province:
                return f"{province}·{city}"
            return province
        if country:
            return country
    return ""


def _extract_tags(page_html: str, title: str, digest: str) -> list[str]:
    tags: list[str] = []

    for block in _object_blocks(page_html, "hashtags"):
        for match in re.finditer(r"(?:title|name)\s*:\s*['\"]([^'\"]+)['\"]", block):
            tags.append(_clean_value(match.group(1)))
    for block in _object_blocks(page_html, "public_tag_info"):
        for match in re.finditer(r"(?:title|name)\s*:\s*['\"]([^'\"]+)['\"]", block):
            tags.append(_clean_value(match.group(1)))

    for text in (title, digest):
        for match in re.finditer(r"#([^#\s，,。；;、|]{1,30})", text or ""):
            tags.append(match.group(1).strip())

    result: list[str] = []
    for tag in tags:
        tag = tag.strip("# ")
        if tag and tag not in result:
            result.append(tag)
    return result[:30]


def _extract_albums(page_html: str, fallback: list[str] | None) -> list[str]:
    albums: list[str] = []
    for block in re.finditer(
        r"appmsg_album_infos\s*:\s*\[(.*?)\]", page_html, re.S
    ):
        for match in re.finditer(r"title\s*:\s*['\"]([^'\"]+)['\"]", block.group(1)):
            albums.append(_clean_value(match.group(1)))
    for value in fallback or []:
        value = _clean_value(value)
        if value:
            albums.append(value)
    return list(dict.fromkeys(albums))


# ---------------------------------------------------------------------------
# 正文提取
# ---------------------------------------------------------------------------


def extract_js_content(page_html: str) -> str | None:
    match = re.search(
        r'<div\b[^>]*\bid\s*=\s*(["\'])js_content\1[^>]*>',
        page_html,
        re.I,
    )
    if not match:
        return None
    start = match.end()
    depth = 1
    for tag in re.finditer(r"<div\b[^>]*>|</div\s*>", page_html[start:], re.I):
        text = tag.group(0)
        if text.startswith("</"):
            depth -= 1
            if depth == 0:
                return page_html[start : start + tag.start()]
        elif not text.rstrip().endswith("/>"):
            depth += 1
    return None


def extract_content_noencode(page_html: str) -> str | None:
    match = re.search(r"content_noencode\s*:\s*(['\"])", page_html)
    if not match:
        return None
    quote = match.group(1)
    index = match.end()
    chars: list[str] = []
    while index < len(page_html):
        char = page_html[index]
        if char == "\\" and index + 1 < len(page_html):
            chars.append(char)
            chars.append(page_html[index + 1])
            index += 2
            continue
        if char == quote:
            return _js_unescape("".join(chars))
        chars.append(char)
        index += 1
    return None


# ---------------------------------------------------------------------------
# 清洗与图片
# ---------------------------------------------------------------------------

GLOBAL_ATTRS = {"style"}
TAG_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "data-src", "alt", "style", "width", "height", "class"},
    "td": {"colspan", "rowspan", "style"},
    "th": {"colspan", "rowspan", "style"},
    "table": {"style", "border", "cellpadding", "cellspacing"},
    "ol": {"start", "style"},
    "li": {"value", "style"},
}


def clean_tree(root: Node) -> None:
    for node in iter_nodes(root):
        if node.tag == "#removed" or node.text is not None:
            continue
        if node.tag in DROP_TAGS:
            node.tag = "#removed"
            continue
        style = node.attrs.get("style", "")
        if re.search(r"display\s*:\s*none", style, re.I):
            node.tag = "#removed"
            continue
        allowed = GLOBAL_ATTRS | TAG_ATTRS.get(node.tag, set())
        node.attrs = {
            key: value for key, value in node.attrs.items() if key in allowed
        }


def resolve_remote_images(root: Node) -> None:
    for node in iter_nodes(root):
        if node.tag != "img":
            continue
        source = normalize_image_url(node.attrs.get("data-src") or node.attrs.get("src"))
        if not source or source.startswith("data:"):
            node.tag = "#removed"
            continue
        node.attrs = {
            "src": source,
            "alt": node.attrs.get("alt", ""),
            **({"style": node.attrs["style"]} if node.attrs.get("style") else {}),
        }


def normalize_image_url(url: str | None) -> str:
    value = (url or "").strip()
    if value.startswith("//"):
        value = "https:" + value
    return value.replace("&amp;", "&")


def guess_extension(url: str, content_type: str, data: bytes) -> str:
    if data.startswith(b"\x89PNG"):
        return ".png"
    if data.startswith(b"\xff\xd8"):
        return ".jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data.lstrip().startswith(b"<svg") or b"<svg" in data[:200]:
        return ".svg"

    content_type = (content_type or "").lower()
    for mime, ext in {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "image/svg+xml": ".svg",
        "image/bmp": ".bmp",
    }.items():
        if mime in content_type:
            return ext

    query = parse_qs(urlparse(url).query)
    fmt = (query.get("wx_fmt") or [""])[0].lower()
    if fmt:
        fmt = "jpg" if fmt == "jpeg" else fmt
        if fmt in {"jpg", "png", "gif", "webp", "svg", "bmp"}:
            return "." + fmt
    path_ext = Path(urlparse(url).path).suffix.lower()
    if path_ext in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp"}:
        return ".jpg" if path_ext == ".jpeg" else path_ext
    return ".jpg"


def localize_images(
    root: Node,
    article_url: str,
    images_dir: Path,
    fetch_image: Callable[[str, str], tuple[bytes, str]],
) -> tuple[int, list[dict[str, str]]]:
    images_dir.mkdir(parents=True, exist_ok=True)
    cache: dict[str, str | None] = {}
    errors: list[dict[str, str]] = []
    counter = 0

    def localize(url: str) -> str | None:
        nonlocal counter
        source = normalize_image_url(url)
        if not source or source.startswith("data:"):
            return None
        if source in cache:
            return cache[source]
        try:
            data, content_type = fetch_image(source, article_url)
        except Exception as exc:  # noqa: BLE001 - 单张图片失败不阻断正文
            errors.append({"url": source, "error": str(exc)[:300]})
            cache[source] = None
            return None
        counter += 1
        filename = f"img_{counter:03d}{guess_extension(source, content_type, data)}"
        (images_dir / filename).write_bytes(data)
        relative = f"images/{filename}"
        cache[source] = relative
        return relative

    for node in list(iter_nodes(root)):
        if node.tag == "img":
            classes = node.attrs.get("class", "")
            if "we-emoji" in classes or "emotion" in classes:
                node.tag = "#removed"
                continue
            original = node.attrs.get("data-src") or node.attrs.get("src")
            relative = localize(original or "")
            if relative:
                attrs = {"src": relative, "alt": node.attrs.get("alt", "")}
                if node.attrs.get("style"):
                    attrs["style"] = node.attrs["style"]
                node.attrs = attrs
            else:
                source = normalize_image_url(original)
                if source.startswith(("http://", "https://")):
                    attrs = {"src": source, "alt": node.attrs.get("alt", "")}
                    if node.attrs.get("style"):
                        attrs["style"] = node.attrs["style"]
                    node.attrs = attrs
                else:
                    node.tag = "#removed"
        elif node.tag and node.tag != "#removed":
            style = node.attrs.get("style", "")
            if "url(" not in style:
                continue

            def replace(match: re.Match[str]) -> str:
                relative = localize(match.group(2))
                return f"url({relative})" if relative else match.group(0)

            node.attrs["style"] = re.sub(
                r"url\((['\"]?)(.*?)\1\)", replace, style, flags=re.I
            )

    return counter, errors


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------


def _md_text(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t\r\n]+", " ", text)
    return text.replace("\\", "\\\\").replace("`", "\\`")


def _plain_text(node: Node) -> str:
    if node.tag == "#removed":
        return ""
    if node.text is not None:
        return node.text
    separator = "\n" if node.tag in {"br", "p", "div", "section", "li", "tr", "h1", "h2", "h3"} else ""
    pieces = [_plain_text(child) for child in node.children]
    return separator.join(piece for piece in pieces if piece)


def render_markdown(root: Node) -> str:
    parts: list[str] = []

    def add(text: str) -> None:
        if text:
            parts.append(text)

    def children_inline(node: Node) -> str:
        return "".join(inline(child) for child in node.children)

    def inline(node: Node) -> str:
        if node.tag == "#removed":
            return ""
        if node.text is not None:
            return _md_text(node.text)
        tag = (node.tag or "").lower()
        if tag == "br":
            return "\n"
        if tag in {"strong", "b"}:
            return f"**{children_inline(node)}**"
        if tag in {"em", "i"}:
            return f"*{children_inline(node)}*"
        if tag in {"del", "s", "strike"}:
            return f"~~{children_inline(node)}~~"
        if tag == "code":
            return f"`{_plain_text(node)}`"
        if tag == "a":
            text = children_inline(node) or _md_text(node.attrs.get("title", ""))
            href = node.attrs.get("href", "").strip()
            if href and not href.lower().startswith("javascript:"):
                return f"[{text}]({href})"
            return text
        if tag == "img":
            source = node.attrs.get("src", "")
            alt = _md_text(node.attrs.get("alt", ""))
            return f"![{alt}]({source})" if source else ""
        if tag == "table":
            return "\n\n" + serialize(node) + "\n\n"
        if tag in BLOCK_TAGS:
            return "\n\n" + children_inline(node) + "\n\n"
        return children_inline(node)

    def block(node: Node) -> None:
        if node.tag == "#removed":
            return
        if node.text is not None:
            text = _md_text(node.text)
            if text.strip():
                add(text)
            return
        tag = (node.tag or "").lower()
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            text = children_inline(node).strip()
            if text:
                add("#" * level + " " + text + "\n\n")
        elif tag == "p":
            text = children_inline(node).strip()
            if text:
                add(text + "\n\n")
        elif tag in {"ul", "ol"}:
            items = [child for child in node.children if child.tag == "li"]
            for index, item in enumerate(items, 1):
                text = children_inline(item).strip()
                if not text:
                    continue
                prefix = f"{index}. " if tag == "ol" else "- "
                add(prefix + text + "\n")
            add("\n")
        elif tag == "blockquote":
            text = children_inline(node).strip()
            if text:
                add("\n".join("> " + line for line in text.splitlines()) + "\n\n")
        elif tag == "pre":
            add("```\n" + _plain_text(node).strip("\n") + "\n```\n\n")
        elif tag == "table":
            add(serialize(node) + "\n\n")
        elif tag == "hr":
            add("---\n\n")
        elif tag in {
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
        }:
            buffer: list[Node] = []

            def flush() -> None:
                text = "".join(inline(child) for child in buffer).strip()
                if text:
                    add(text + "\n\n")
                buffer.clear()

            for child in node.children:
                if (child.tag or "").lower() in BLOCK_TAGS:
                    flush()
                    block(child)
                else:
                    buffer.append(child)
            flush()
        else:
            for child in node.children:
                block(child)

    for child in root.children:
        block(child)

    text = "".join(parts)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------


@dataclass
class ParsedArticle:
    title: str
    author: str
    account: str
    publish_time: str
    location: str
    tags: list[str]
    albums: list[str]
    digest: str
    root: Node
    image_count: int = 0
    image_errors: list[dict[str, str]] = field(default_factory=list)
    content_hash: str = ""


def parse_article(
    page_html: str,
    url: str,
    fallback: dict[str, Any] | None = None,
) -> ParsedArticle:
    fallback = fallback or {}
    picture_urls = extract_picture_images(page_html)
    is_picture_page = bool(picture_urls) and (
        "page_share_img" in page_html
        or re.search(r"appmsg_type\s*=\s*['\"]9['\"]", page_html)
        or "share_content_page" in page_html
    )
    if is_picture_page:
        content_html = _picture_content_html(picture_urls)
    else:
        content_html = extract_js_content(page_html) or extract_content_noencode(
            page_html
        )
    if not content_html or not content_html.strip():
        raise ContentError("未找到正文（js_content / content_noencode / 图片帖）")

    root = parse_fragment(content_html)
    clean_tree(root)

    title = (
        _meta_content(page_html, "og:title")
        or _js_assignment(page_html, "msg_title")
        or str(fallback.get("title") or "")
    )
    account = ""
    nick_match = re.search(
        r'var\s+nickname\s*=\s*htmlDecode\(\s*(["\'])(.*?)\1\s*\)',
        page_html,
        re.S,
    )
    if nick_match:
        account = _clean_value(nick_match.group(2))
    if not account:
        account = _js_assignment(page_html, "nickname")
    if not account:
        nick_name_match = re.search(
            r"nick_name\s*:\s*['\"]([^'\"]+)['\"]", page_html
        )
        if nick_name_match:
            account = _clean_value(nick_name_match.group(1))

    author = (
        _js_assignment(page_html, "author")
        or _meta_content(page_html, "author")
        or _meta_content(page_html, "og:article:author")
        or str(fallback.get("author") or "")
    )
    if not author:
        author = account

    publish_time = _extract_publish_time(
        page_html, str(fallback.get("publish_time") or "")
    )
    location = _extract_location(page_html)
    digest = (
        _meta_content(page_html, "og:description")
        or _meta_content(page_html, "description")
        or str(fallback.get("digest") or "")
    )
    tags = _extract_tags(page_html, title, digest)
    albums = _extract_albums(page_html, fallback.get("albums"))

    content_hash = hashlib.sha256(render_html(root).encode("utf-8")).hexdigest()
    return ParsedArticle(
        title=title,
        author=author,
        account=account,
        publish_time=publish_time,
        location=location,
        tags=tags,
        albums=albums,
        digest=digest,
        root=root,
        content_hash=content_hash,
    )
