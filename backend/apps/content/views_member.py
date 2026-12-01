"""MOD-055：用户端信息公开 API（IFC-232~234）。"""
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.errors import ApiError, NotFound
from apps.core.permissions import IsMember

from .media import serve_media_file, verify_media_sig
from .covers import serve_cover, verify_cover_sig
from .models import MediaItem
from .posts import PostService
from . import engagement


class InfoListView(APIView):
    permission_classes = [IsMember]

    def get(self, request):
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
            page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 100)
        except (TypeError, ValueError):
            page, page_size = 1, 20
        qs = PostService.member_queryset()
        rows = qs[(page - 1) * page_size: page * page_size]
        return Response({
            "count": qs.count(), "page": page, "page_size": page_size,
            "results": [{"id": row.id, "title": row.title,
                         "published_at": row.published_at,
                         "publication": PostService.publication_out(row),
                         "summary": PostService.summary(row)} for row in rows],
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
        return Response(PostService.render_for_member(post, fmt))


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
