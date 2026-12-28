from django.apps import AppConfig


class PollsConfig(AppConfig):
    name = "apps.polls"
    verbose_name = "业主投票"

    def ready(self) -> None:
        from apps.core.attachments import register_attachment_policy
        from apps.core.user_refs import register_user_reference

        from .models import Participant, Poll, PollResponse

        register_user_reference(Poll, "creator", on_conflict="move_all")
        from .services import merge_participants, merge_responses

        register_user_reference(Participant, "user", on_conflict="custom", handler=merge_participants)
        register_user_reference(PollResponse, "user", on_conflict="custom", handler=merge_responses)
        register_attachment_policy("poll", PollAttachmentPolicy())


class PollAttachmentPolicy:
    def can_open(self, linked_id, principal):
        from .models import Poll

        # 与投票详情一致，所有已登录的普通用户都可以阅读活动材料。
        return (principal is not None and not getattr(principal, "is_admin_principal", False)
                and principal.status == "ACTIVE" and Poll.objects.filter(pk=linked_id).exists())
