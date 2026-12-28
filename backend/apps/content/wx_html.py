"""公众号归档 CLI 和信息公开同步共用的 HTML 解析器。"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Iterator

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
