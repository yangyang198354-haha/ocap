"""MOD-055：用户端信息公开 API（IFC-232~234）。"""
from django.core import signing
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, NotFound
from apps.core.permissions import IsMember

from .media import serve_media_file, verify_media_sig
from .covers import serve_cover, verify_cover_sig
from .models import MediaItem
from .posts import PostService
from .discovery import discover
from .conf import interaction_enabled
from . import engagement, sync


INFO_CURSOR_SALT = "content.info-list"


def _info_row(post):
    return {"id": post.id, "title": post.title, "published_at": post.published_at,
            "publication": PostService.publication_out(post), "summary": PostService.summary(post)}


def _info_feed(queryset, cursor, page_size):
    if cursor:
        try:
            if len(cursor) > 512:
                raise ValueError
            timestamp, post_id = signing.loads(cursor, salt=INFO_CURSOR_SALT)
            published_at = parse_datetime(timestamp) if timestamp is not None else None
            if timestamp is not None and published_at is None:
                raise ValueError
        except (signing.BadSignature, TypeError, ValueError):
            raise ApiError("INVALID_CURSOR", "加载位置无效，请刷新列表", 400) from None
        if published_at is None:
            queryset = queryset.filter(published_at__isnull=True, id__lt=post_id)
        else:
            queryset = queryset.filter(Q(published_at__lt=published_at) |
                                       Q(published_at=published_at, id__lt=post_id) |
                                       Q(published_at__isnull=True))
    rows = list(queryset[:page_size + 1])
    next_cursor = None
    if len(rows) > page_size:
        last = rows[page_size - 1]
        date = last.published_at.isoformat() if last.published_at else None
        next_cursor = signing.dumps([date, last.id], salt=INFO_CURSOR_SALT)
    return Response({"results": [_info_row(row) for row in rows[:page_size]], "next_cursor": next_cursor})


class InfoListView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
            page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 100)
        except (TypeError, ValueError):
            page, page_size = 1, 20
        def respond(data):
            if request.query_params.get("sync") == "1" and "results" in data:
                data = sync.window(data, request.query_params.get("known", ""))
            return Response(data)

        if request.query_params.get("discovery") == "1":
            return respond(discover(request, page_size))
        qs = PostService.member_queryset()
        if request.query_params.get("feed") == "1":
            return _info_feed(qs, request.query_params.get("cursor"), page_size)
        rows = qs[(page - 1) * page_size: page * page_size]
        return respond({
            "count": qs.count(), "page": page, "page_size": page_size,
            "results": [_info_row(row) for row in rows],
        })


class InfoDetailView(APIView):
    permission_classes = [IsMember]

    def get(self, request, post_id):
        fmt = request.query_params.get("fmt", "html")
        if fmt not in {"html", "blocks"}:
            raise ApiError("INVALID_QUERY", "fmt 不合法", 400)
        post = PostService.member_queryset().filter(id=post_id).first()
        if post is None:
            raise NotFound("内容不存在")
        if fmt == "blocks" and request.query_params.get("sync") == "1":
            return Response(sync.detail(post, interaction_enabled(), request.query_params.get("known")))
        return Response({**PostService.render_for_member(post, fmt), "interaction_enabled": interaction_enabled()})


def interaction_data(request):
    if not isinstance(request.data, dict):
        raise ApiError("INVALID_VALUE", "请求内容必须是对象", 400)
    return request.data


class InfoEngagementView(APIView):
    permission_classes = [IsMember]

    def get(self, request, post_id):
        return Response(engagement.summary(engagement.published_post(post_id), request.user))


class InfoReadView(APIView):
    permission_classes = [IsMember]

    def post(self, request, post_id):
        return Response(engagement.record_read(post_id, request.user))


class InfoLikeView(APIView):
    permission_classes = [IsMember]

    def put(self, request, post_id):
        liked = engagement.require_liked(interaction_data(request))
        return Response(engagement.like_post(post_id, request.user, liked))


class InfoCommentsView(APIView):
    permission_classes = [IsMember]

    def get(self, request, post_id):
        engagement.require_interaction()
        post = engagement.published_post(post_id)
        try:
            page = max(1, int(request.query_params.get("page", 1)))
            page_size = min(50, max(1, int(request.query_params.get("page_size", 20))))
        except (ValueError, TypeError):
            raise ApiError("INVALID_QUERY", "分页参数不合法", 400)
        thread_id = request.query_params.get("thread_id")
        if thread_id is not None:
            thread_id = engagement.integer_id(thread_id, "thread_id")
            if not post.comments.filter(id=thread_id, parent__isnull=True).exists():
                raise NotFound("留言主题不存在")
        qs = engagement.comments_query(post, request.user).filter(root_id=thread_id)
        return Response({"count": qs.count(), "page": page, "page_size": page_size,
                         "results": [engagement.comment_out(row) for row in qs[(page-1)*page_size:page*page_size]]})

    def post(self, request, post_id):
        return Response(engagement.create_comment(post_id, request.user, interaction_data(request)), status=201)


class InfoCommentLikeView(APIView):
    permission_classes = [IsMember]

    def put(self, request, post_id, comment_id):
        liked = engagement.require_liked(interaction_data(request))
        return Response(engagement.like_comment(post_id, comment_id, request.user, liked))


class MediaFileView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, media_id):
        sig = request.query_params.get("sig", "")
        if not verify_media_sig(media_id, sig):
            raise ApiError("MEDIA_SIGNATURE_INVALID", "链接无效或已过期", 403)
        row = MediaItem.objects.filter(id=media_id).first()
        if row is None:
            raise NotFound("素材不存在")
        return serve_media_file(request, row)


class CoverFileView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, media_id):
        crop = verify_cover_sig(media_id, request.query_params.get("sig", ""))
        row = MediaItem.objects.filter(id=media_id).first()
        if row is None:
            raise NotFound("素材不存在")
        return serve_cover(request, row, crop)
