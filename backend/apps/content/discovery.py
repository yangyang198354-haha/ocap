"""小程序信息公开列表。仅从已发布版本取正文、展示位和分类。"""
from collections import Counter
from datetime import date
from hashlib import sha256

from django.core import signing
from django.db.models import Count, Exists, F, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.core.errors import ApiError
from apps.core.models import SystemConfig

from .conf import interaction_enabled
from .models import PostRead, PostLike, PostComment
from .posts import PostService
from .richtext import render_text

CATEGORY_KEY = "content.info_categories"
DEFAULT_CATEGORIES = ["通知公告", "小区事务", "业委会动态", "财务公示", "政策法规", "社区生活"]
# 前台标签栏最多展示的公众号标签数量（按文章篇数降序）。
MAX_DISCOVERY_TAGS = 50


def categories():
    return SystemConfig.objects.filter(pk=CATEGORY_KEY).values_list("value", flat=True).first() or [
        {"name": name, "enabled": True} for name in DEFAULT_CATEGORIES]


def active_categories():
    return [item["name"] for item in categories() if item["enabled"]]


def tag_index():
    """扫描成员可见已发布文章，返回（标签按篇数降序, 标签→文章ID列表）。

    不依赖数据库 JSON contains 查询（SQLite 不支持），社区内容量级下直接
    读取 publication 字段；ID 列表在筛选时按批 IN，避开 SQLite 变量上限。
    """
    counter: Counter[str] = Counter()
    ids_by_tag: dict[str, list[int]] = {}
    rows = PostService.member_queryset().values_list("id", "publication")
    for post_id, publication in rows:
        for raw_tag in (publication or {}).get("tags") or []:
            tag = str(raw_tag).strip()
            if not tag:
                continue
            counter[tag] += 1
            ids_by_tag.setdefault(tag, []).append(post_id)
    ordered = [name for name, _ in counter.most_common(MAX_DISCOVERY_TAGS)]
    return ordered, ids_by_tag


def tag_filter(tag_ids: list[int]) -> Q:
    """把标签命中的文章 ID 构造成分批 OR 条件，兼容 SQLite 999 变量上限。"""
    condition = Q(pk__in=tag_ids[:900])
    for start in range(900, len(tag_ids), 900):
        condition |= Q(pk__in=tag_ids[start:start + 900])
    return condition


def _count(model):
    rows = model.objects.filter(post_id=OuterRef("pk")).order_by().values("post_id").annotate(n=Count("pk"))
    return Coalesce(Subquery(rows.values("n")), 0)


def _search(qs, keyword):
    # 旧文章可能尚未建立索引。索引只用于缩小范围，命中后再核对当前发布正文。
    candidates = qs.filter(Q(search_index__body_text__icontains=keyword) |
                           Q(search_index__isnull=True) |
                           Q(search_index__updated_at__lt=F("published_at")))
    ids = [pk for pk, doc in candidates.values_list("id", "doc").iterator(chunk_size=100)
           if keyword.casefold() in render_text(doc, include_placeholders=False).casefold()]
    return qs.filter(Q(title__icontains=keyword) | Q(pk__in=ids))


def _entry(post, keyword, enabled, placement=""):
    summary = PostService.summary(post)
    if keyword:
        text = render_text(post.doc, include_placeholders=False)
        pos = text.casefold().find(keyword.casefold())
        if pos >= 0:
            summary = ("…" if pos > 10 else "") + text[max(0, pos - 10):pos + len(keyword) + 60].strip()
    entry = {"id": post.id, "title": post.title, "published_at": post.published_at,
            "publication": PostService.publication_out(post), "summary": summary, "placement": placement,
            "is_read": post.is_read}
    if enabled:
        entry.update(read_count=post.read_count, like_count=post.like_count, comment_count=post.comment_count)
    return entry


def discover(request, size):
    params = request.query_params
    keyword, category, tag, read, sort, start, end = (
        params.get(key, "").strip() for key in
        ("q", "category", "tag", "read", "sort", "start", "end"))
    if (len(keyword) > 80 or len(category) > 16 or len(tag) > 20
            or read not in ("", "read", "unread")
            or sort not in ("", "read_count", "comment_count")):
        raise ApiError("INVALID_QUERY", "筛选参数不合法", 400)
    enabled = interaction_enabled()
    if not enabled and sort:
        if params.get("cursor"):
            raise ApiError("INFO_INTERACTION_DISABLED", "信息公开互动已关闭，请刷新列表", 403)
        sort = ""
    qs = PostService.member_queryset().annotate(
        is_read=Exists(PostRead.objects.filter(user=request.user, post_id=OuterRef("pk"))))
    if enabled:
        qs = qs.annotate(read_count=_count(PostRead), like_count=_count(PostLike), comment_count=_count(PostComment))
    try:
        if start:
            qs = qs.filter(published_at__date__gte=date.fromisoformat(start))
        if end:
            qs = qs.filter(published_at__date__lte=date.fromisoformat(end))
        if start and end and date.fromisoformat(start) > date.fromisoformat(end):
            raise ValueError
    except ValueError:
        raise ApiError("INVALID_QUERY", "请检查起止日期", 400) from None
    labels = active_categories()
    tags, tag_ids = tag_index()
    if category:
        qs = qs.filter(publication__category=category) if category in labels else qs.none()
    if tag:
        matched = tag_ids.get(tag)
        qs = qs.filter(tag_filter(matched)) if matched else qs.none()
    if read:
        qs = qs.filter(is_read=(read == "read"))
    if keyword:
        qs = _search(qs, keyword)
    total = qs.count()
    if params.get("count_only") == "1":
        return {"count": total, "interaction_enabled": enabled}
    context = [request.user.pk, keyword, category, tag, read, sort, start, end]
    salt = "content.discovery." + sha256(str(context).encode()).hexdigest()
    cursor = params.get("cursor")
    special, excluded = [], []
    if cursor:
        try:
            if len(cursor) > 512:
                raise ValueError
            stamp, pk, value, excluded = signing.loads(cursor, salt=salt)
        except (signing.BadSignature, ValueError, TypeError):
            raise ApiError("INVALID_CURSOR", "加载位置无效，请刷新列表", 400) from None
        after = Q(published_at__isnull=True, id__lt=pk)
        if stamp:
            when = parse_datetime(stamp)
            after = Q(published_at__lt=when) | Q(published_at=when, id__lt=pk) | Q(published_at__isnull=True)
        if sort:
            after = Q(**{sort + "__lt": value}) | (Q(**{sort: value}) & after)
        qs = qs.filter(after)
    elif not any(context[1:]):
        for post in qs.filter(publication__pin_until__gte=timezone.localdate().isoformat())[:2]:
            special.append(_entry(post, "", enabled, "pin"))
            excluded.append(post.pk)
        feature = qs.exclude(pk__in=excluded).filter(publication__featured=True).first()
        if feature:
            special.append(_entry(feature, "", enabled, "feature"))
            excluded.append(feature.pk)
    order = ["-" + sort] if sort else []
    rows = list(qs.exclude(pk__in=excluded).order_by(*order, F("published_at").desc(nulls_last=True), "-id")[:size + 1])
    following = None
    if len(rows) > size:
        last = rows[size - 1]
        stamp = last.published_at.isoformat() if last.published_at else None
        following = signing.dumps([stamp, last.pk, getattr(last, sort, None), excluded], salt=salt)
    return {"results": special + [_entry(row, keyword, enabled) for row in rows[:size]], "next_cursor": following,
            "count": total, "categories": labels, "tags": tags, "interaction_enabled": enabled}
