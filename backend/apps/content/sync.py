"""按当前可见窗口同步，顺序表同时表达置顶、移除、翻页边界。"""
import hashlib
import json
import re

from django.core.serializers.json import DjangoJSONEncoder

from .conf import ContentSettings
from .covers import COVER_CACHE_VERSION
from .models import MediaItem
from .styles import StyleService


def stamp(*values):
    data = json.dumps(values, cls=DjangoJSONEncoder, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()[:24]


def lifetime():
    return max(0, int(ContentSettings.get("content.media.url_ttl_seconds")) - 30)


def media_versions(ids):
    return {str(pk): stamp(pk, digest, updated) for pk, digest, updated in
            MediaItem.objects.filter(pk__in=ids).values_list("pk", "sha256", "updated_at")}


def window(data, known):
    rows = data["results"]
    covers = media_versions({row["publication"]["cover_media_id"] for row in rows
                             if row["publication"].get("cover_media_id")})
    previous = set(known.split(",")) if len(known) <= 3500 else set()
    order, changes = [], []
    for row in rows:
        pub = row["publication"]
        media = pub.get("cover_media_id")
        if media in covers:
            pub["image_version"] = stamp(covers[media], pub.get("cover_crop"), COVER_CACHE_VERSION)
        stable = {k: v for k, v in pub.items() if k not in ("cover_url", "cover_thumbnail_url")}
        key = stamp({**row, "publication": stable})
        order.append(key)
        if key not in previous:
            changes.append({**row, "revision": key})
    return {**data, "results": changes, "order": order, "valid_for": lifetime()}


def detail(post, enabled, known):
    from .posts import PostService
    # 不按签名字符串判断内容变化。即使本地有正文，仍由视图先检查发布状态。
    media = media_versions(post.media_links.values_list("media_id", flat=True))
    revision = stamp(post.pk, post.updated_at, post.published_at, post.title, post.doc,
                     post.publication, StyleService.resolve_tokens(post.style_key), media, enabled)
    if known == revision:
        return {"unchanged": True, "revision": revision}
    data = PostService.render_for_member(post, "blocks")

    def annotate(blocks):
        for block in blocks or []:
            match = re.search(r"/content/media/([\da-f-]+)/file", block.get("src") or "")
            if match and match[1] in media:
                block["image_version"] = media[match[1]]
            annotate(block.get("children"))
            for item in block.get("items") or []:
                annotate(item)

    for page in data["pages"]:
        annotate(page.get("blocks"))
    return {**data, "interaction_enabled": enabled, "revision": revision, "valid_for": lifetime()}
