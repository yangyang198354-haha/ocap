"""账号主体与凭据（MOD-003）。"""
import secrets
import uuid

from django.db import models


def generate_maple_id():
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    while True:
        value = "hf_" + "".join(secrets.choice(alphabet) for _ in range(6))
        if not User.objects.filter(maple_id=value).exists() and not RetiredMapleId.objects.filter(pk=value).exists():
            return value


class RetiredMapleId(models.Model):
    value = models.CharField(max_length=20, primary_key=True)


class User(models.Model):
    maple_id = models.CharField(max_length=20, unique=True, default=generate_maple_id)
    maple_changed_at = models.DateTimeField(null=True, blank=True)

    EMAIL_STATES = [
        ("NONE", "无"), ("UNVERIFIED_REG", "注册未验证"),
        ("UNVERIFIED_CHANGED", "修改未验证"), ("VERIFIED", "已验证"),
    ]
    STATUSES = [("ACTIVE", "正常"), ("CANCELLED", "已注销")]

    account_no = models.CharField(max_length=10, unique=True)
    phone = models.CharField(max_length=11, unique=True, null=True, blank=True)
    email = models.CharField(max_length=254, null=True, blank=True)
    email_state = models.CharField(max_length=20, choices=EMAIL_STATES, default="NONE")
    verified_email = models.CharField(max_length=254, unique=True, null=True, blank=True)
    password = models.CharField(max_length=128, null=True, blank=True)
    nickname = models.CharField(max_length=30, null=True, blank=True)
    avatar_attachment_id = models.UUIDField(null=True, blank=True)
    gender = models.SmallIntegerField(null=True, blank=True)
    birthday = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=STATUSES, default="ACTIVE")
    created_at = models.DateTimeField(auto_now_add=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    last_active_at = models.DateTimeField(null=True, blank=True)
    login_count = models.PositiveBigIntegerField(default=0)
    last_login_client = models.CharField(max_length=12, blank=True)
    last_login_method = models.CharField(max_length=16, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    # MOD-023：界面风格偏好；NULL = 未选择（客户端按默认风格 bento 解释）
    theme_key = models.CharField(max_length=32, null=True, blank=True)
    # MOD-153 / REQ-FUNC-263：签名档（纯文本，≤100 字）
    signature = models.CharField(max_length=100, blank=True, default="")
    # MOD-153 / REQ-FUNC-262：实名展示开关，默认关闭（C-83）
    real_name_visible = models.BooleanField(default=False)

    is_admin_principal = False
    is_authenticated = True

    @property
    def identity_label(self) -> str:
        return f"用户#{self.pk}"

    @property
    def avatar_url(self) -> str | None:
        if not self.avatar_attachment_id:
            return None
        return f"/api/v1/attachments/{self.avatar_attachment_id}/download"


class LoginEvent(models.Model):
    """会员成功登录记录，独立于会过期或撤销的登录令牌。"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_events")
    occurred_at = models.DateTimeField()
    client = models.CharField(max_length=12)
    method = models.CharField(max_length=16)


class AdminAccount(models.Model):
    username = models.CharField(max_length=32, unique=True)
    password = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by_admin_id = models.IntegerField(null=True, blank=True)
    # MOD-068：管理端界面风格偏好；NULL = 未选择（客户端按默认风格 bento 解释）
    theme_key = models.CharField(max_length=32, null=True, blank=True)

    is_admin_principal = True
    is_authenticated = True

    @property
    def identity_label(self) -> str:
        return f"管理员{self.username}"


class WeChatIdentity(models.Model):
    CHANNELS = [("MINIAPP", "小程序"), ("WEB", "网站")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="wechat_identities")
    channel = models.CharField(max_length=8, choices=CHANNELS)
    openid = models.CharField(max_length=64)
    unionid = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["channel", "openid"], name="uniq_wechat_channel_openid")]


class AuthToken(models.Model):
    PRINCIPALS = [("MEMBER", "用户"), ("ADMIN", "管理员")]
    KINDS = [("IDLE", "闲置"), ("EXTENDED", "延长"), ("REMEMBER", "记住我")]

    key_hash = models.CharField(max_length=64, unique=True)
    principal = models.CharField(max_length=8, choices=PRINCIPALS)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name="tokens")
    admin = models.ForeignKey(AdminAccount, on_delete=models.CASCADE, null=True, blank=True, related_name="tokens")
    session_kind = models.CharField(max_length=8, choices=KINDS, default="IDLE")
    created_at = models.DateTimeField(auto_now_add=True)
    last_active_at = models.DateTimeField()


class VerificationCode(models.Model):
    TARGET_TYPES = [("PHONE", "手机号"), ("EMAIL", "邮箱")]

    target = models.CharField(max_length=254)
    target_type = models.CharField(max_length=8, choices=TARGET_TYPES)
    purpose = models.CharField(max_length=20)
    code_hmac = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.SmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    ip = models.CharField(max_length=45, null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["target", "purpose", "created_at"])]


class WeChatLoginState(models.Model):
    state_hash = models.CharField(max_length=64, primary_key=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)


class LoginTicket(models.Model):
    ticket_hash = models.CharField(max_length=64, primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_tickets")
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)


def _uuid_default():
    return uuid.uuid4()
