from django.apps import AppConfig
from django.core.checks import Warning, register


class ContentConfig(AppConfig):
    name = "apps.content"
    verbose_name = "内容中心"

    def ready(self):
        from django.conf import settings
        from functools import partial
        from apps.core.user_refs import register_user_reference
        from .models import CommentLike, PostComment, PostLike, PostRead
        from .engagement import merge_reactions

        register_user_reference(PostComment, "user", on_conflict="move_all")
        for model, target in ((PostRead, "post_id"), (PostLike, "post_id"), (CommentLike, "comment_id")):
            register_user_reference(model, "user", on_conflict="custom",
                                    handler=partial(merge_reactions, model, target))

        def check_key(app_configs, **kwargs):
            if not getattr(settings, "CONTENT_CRED_ENC_KEY", ""):
                return [Warning("未配置 CONTENT_CRED_ENC_KEY，内容中心凭据保存将返回 503",
                                id="content.W001")]
            return []

        register(check_key)
