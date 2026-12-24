"""已发布文章的用户互动；纯文本留言、幂等点赞及按用户去重阅读。"""
from django.db import transaction
from django.db.models import Count, Exists, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce

from apps.core.errors import ApiError, NotFound
from .conf import interaction_enabled
from .models import CommentLike, ContentPost, PostComment, PostLike, PostRead


def published_post(post_id, *, lock=False):
    qs = ContentPost.objects.filter(id=post_id, status="PUBLISHED")
    post = (qs.select_for_update() if lock else qs).first()
    if post is None:
        raise NotFound("内容不存在或已下线")
    return post


def summary(post, user):
    enabled = interaction_enabled()
    result = {"read_count": post.reads.count(), "interaction_enabled": enabled}
    if enabled:
        result.update(like_count=post.likes.count(), comment_count=post.comments.count(),
                      liked=post.likes.filter(user=user).exists())
    return result


def require_interaction():
    if not interaction_enabled():
        raise ApiError("INFO_INTERACTION_DISABLED", "信息公开互动已关闭", 403)


def author(user):
    # 仅返回公开身份，不带手机号、邮箱、真实姓名。
    return {"id": user.id, "name": user.nickname or user.identity_label}


def comments_query(post, user):
    # 分别统计点赞和回复，避免两个一对多 JOIN 产生乘积。
    likes = CommentLike.objects.filter(comment_id=OuterRef("pk")).values("comment_id").annotate(n=Count("pk"))
    replies = PostComment.objects.filter(root_id=OuterRef("pk")).values("root_id").annotate(n=Count("pk"))
    return PostComment.objects.filter(post=post).select_related("user", "parent__user").annotate(
        like_count=Coalesce(Subquery(likes.values("n"), output_field=IntegerField()), 0),
        reply_count=Coalesce(Subquery(replies.order_by().values("n"), output_field=IntegerField()), 0),
        liked=Exists(CommentLike.objects.filter(comment_id=OuterRef("pk"), user=user)),
    )


def merge_reactions(model, target, primary_id, secondary_id):
    primary_targets = list(model.objects.filter(user_id=primary_id).values_list(target, flat=True))
    rows = model.objects.filter(user_id=secondary_id)
    rows.filter(**{target + "__in": primary_targets}).delete()
    moved = rows.update(user_id=primary_id)
    return [f"move_{model._meta.model_name}:{moved}"]


def comment_out(row):
    return {"id": row.id, "body": row.body, "author": author(row.user),
            "parent_id": row.parent_id, "root_id": row.root_id,
            "reply_to": author(row.parent.user) if row.parent_id else None,
            "created_at": row.created_at, "like_count": row.like_count,
            "liked": row.liked, "reply_count": row.reply_count}


def integer_id(value, field):
    if isinstance(value, bool) or not str(value).isdigit() or len(str(value)) > 18 or int(value) < 1:
        raise ApiError("INVALID_VALUE", f"{field} 不合法", 400)
    return int(value)


def require_liked(data):
    liked = data.get("liked")
    if type(liked) is not bool:
        raise ApiError("INVALID_VALUE", "liked 必须是布尔值", 400)
    return liked


@transaction.atomic
def record_read(post_id, user):
    post = published_post(post_id, lock=True)
    PostRead.objects.get_or_create(post=post, user=user)
    return summary(post, user)


@transaction.atomic
def like_post(post_id, user, liked):
    require_interaction()
    post = published_post(post_id, lock=True)
    if liked:
        PostLike.objects.get_or_create(post=post, user=user)
    else:
        PostLike.objects.filter(post=post, user=user).delete()
    return summary(post, user)


@transaction.atomic
def create_comment(post_id, user, data):
    require_interaction()
    body = data.get("body")
    if not isinstance(body, str) or not body.strip() or len(body.strip()) > 1000:
        raise ApiError("INVALID_VALUE", "留言需为 1–1000 字的文本", 400)
    post = published_post(post_id, lock=True)
    parent = None
    if data.get("parent_id") is not None:
        parent_id = integer_id(data["parent_id"], "parent_id")
        parent = PostComment.objects.filter(post=post, id=parent_id).first()
        if parent is None:
            raise NotFound("被回复的留言不存在")
    row = PostComment.objects.create(post=post, user=user, body=body.strip(), parent=parent,
                                     root_id=(parent.root_id or parent.id) if parent else None)
    return {"comment": comment_out(comments_query(post, user).get(pk=row.pk)),
            "engagement": summary(post, user)}


@transaction.atomic
def like_comment(post_id, comment_id, user, liked):
    require_interaction()
    post = published_post(post_id, lock=True)
    row = PostComment.objects.filter(post=post, id=comment_id).first()
    if row is None:
        raise NotFound("留言不存在")
    if liked:
        CommentLike.objects.get_or_create(comment=row, user=user)
    else:
        CommentLike.objects.filter(comment=row, user=user).delete()
    return comment_out(comments_query(post, user).get(pk=row.pk))
