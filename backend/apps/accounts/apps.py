from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    verbose_name = "账号与登录"

    def ready(self) -> None:
        from apps.core.user_refs import register_user_reference

        from .models import AuthToken, LoginEvent, LoginTicket, User, WeChatIdentity

        register_user_reference(WeChatIdentity, "user", on_conflict="move_all")
        register_user_reference(AuthToken, "user", on_conflict="delete_secondary")
        register_user_reference(LoginTicket, "user", on_conflict="delete_secondary")
        # 合并后，登录明细与累计次数仍归当时登录的账号。
        register_user_reference(LoginEvent, "user", on_conflict="keep_primary")
        _ = User
