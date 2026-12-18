"""MOD-054：响应映射（IFC-190~231）。"""
from .media import sign_media_url
from .models import ContentPost, MediaItem
from .posts import PostService
from .search_index import SearchIndexService


def post_out(post: ContentPost, *, include_doc: bool = False) -> dict:
    data = {
        "id": post.id, "title": post.title, "status": post.status,
        "style_key": post.style_key, "published_at": post.published_at,
        "created_at": post.created_at, "updated_at": post.updated_at,
        "created_by_label": post.created_by_label,
        "text_confirmed": PostService.is_text_confirmed(post),
        "has_revision": bool(post.revision),
    }
    if include_doc:
        editable = PostService.editable(post)
        data.update(editable)
        data["media_urls"] = PostService.media_url_map(editable["doc"])
        data["searchability"] = SearchIndexService.searchability(post, editable["doc"])
        cover = editable["publication"].get("cover_media_id")
        if cover:
            data["media_urls"][cover] = sign_media_url(cover)
    else:
        data["publication"] = PostService.publication_out(post)
    return data


def media_out(row: MediaItem) -> dict:
    return {
        "id": str(row.id), "media_type": row.media_type, "source": row.source,
        "state": row.state, "title": row.title, "original_name": row.original_name,
        "size": row.size, "content_type": row.content_type,
        "url": sign_media_url(row.id), "created_at": row.created_at,
        "in_use": row.post_links.filter(post__status="PUBLISHED").exists(),
    }
