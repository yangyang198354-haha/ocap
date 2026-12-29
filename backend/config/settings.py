"""ocap Django 设置（生产默认值；测试见 test_settings.py）。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
# CR-024：不再使用固定默认密钥。缺失时仅在 DEBUG 或显式允许（测试设置）下生成进程内随机值，否则拒绝启动。
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG or os.environ.get("DJANGO_ALLOW_EPHEMERAL_SECRET") == "1":
        import secrets as _secrets

        SECRET_KEY = _secrets.token_urlsafe(50)
    else:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured("必须通过环境变量 DJANGO_SECRET_KEY 提供密钥")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
                 if h.strip()]

INSTALLED_APPS = [
    "rest_framework",
    "apps.core",
    "apps.integrations",
    "apps.accounts",
    "apps.registry",
    "apps.residency",
    "apps.committee",
    "apps.identity",
    "apps.approval",
    "apps.resolutions",
    "apps.claims",
    "apps.income",
    "apps.ledger",
    "apps.polls",
    "apps.jobs",
    "apps.content",
    "apps.cyber",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CONTENT_IP_CITY_LOOKUP_ENABLED = os.environ.get("CONTENT_IP_CITY_LOOKUP_ENABLED", "1") == "1"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

# 生产默认 MySQL；测试用 SQLite 内存库（test_settings.py）
if os.environ.get("DB_ENGINE", "sqlite") == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ.get("DB_NAME", "ocap"),
            "USER": os.environ.get("DB_USER", "ocap"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4", **({"ssl": {"ssl-mode": "DISABLED"}}
                        if os.environ.get("DB_SSL_DISABLED", "0") == "1" else {})},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
MEDIA_ROOT = BASE_DIR / "var" / "attachments"
APPROVAL_PDF_FONT_PATH = os.environ.get("APPROVAL_PDF_FONT_PATH", "")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.TokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "apps.core.errors.exception_handler",
}

# ---- 业务配置（SystemConfig 覆写；凭据只读环境变量）----
TRUSTED_PROXY_ADDRS = {
    a.strip() for a in os.environ.get("TRUSTED_PROXY_ADDRS", "127.0.0.1,::1").split(",") if a.strip()
}
WECHAT_MINIAPP_APPID = os.environ.get("WECHAT_MINIAPP_APPID", "")
WECHAT_MINIAPP_SECRET = os.environ.get("WECHAT_MINIAPP_SECRET", "")
WECHAT_WEB_APPID = os.environ.get("WECHAT_WEB_APPID", "")
WECHAT_WEB_SECRET = os.environ.get("WECHAT_WEB_SECRET", "")
WECHAT_WEB_REDIRECT_URI = os.environ.get("WECHAT_WEB_REDIRECT_URI", "")
WECHAT_WEB_FRONTEND_URL = os.environ.get("WECHAT_WEB_FRONTEND_URL", "/login/wechat")
WECHAT_API_TIMEOUT = 5

ALIYUN_ACCESS_KEY_ID = os.environ.get("ALIYUN_ACCESS_KEY_ID", "")
ALIYUN_ACCESS_KEY_SECRET = os.environ.get("ALIYUN_ACCESS_KEY_SECRET", "")
ALIYUN_SMS_SIGN_NAME = os.environ.get("ALIYUN_SMS_SIGN_NAME", "")
ALIYUN_SMS_TEMPLATE_CODE = os.environ.get("ALIYUN_SMS_TEMPLATE_CODE", "")
# 号码认证服务使用系统赠送模板，旧短信服务仍使用上面的单模板配置。
ALIYUN_PNVS_TEMPLATES = {
    "LOGIN": os.environ.get("ALIYUN_SMS_TEMPLATE_LOGIN", "100001"),
    "REGISTER": os.environ.get("ALIYUN_SMS_TEMPLATE_REGISTER", "100001"),
    "CHANGE_PHONE": os.environ.get("ALIYUN_SMS_TEMPLATE_CHANGE_PHONE", "100002"),
    "BIND_PHONE": os.environ.get("ALIYUN_SMS_TEMPLATE_BIND_PHONE", "100004"),
    "MAPLE_CHANGE": "100005",  # 个人版赠送的验证绑定手机号模板
    "CANCEL": os.environ.get("ALIYUN_SMS_TEMPLATE_CANCEL", "100005"),
}
ALIYUN_SMS_TEMPLATE_TTL_MINUTES = int(os.environ.get("ALIYUN_SMS_TEMPLATE_TTL_MINUTES", "5"))
SMS_GATEWAY_BACKEND = os.environ.get("SMS_GATEWAY_BACKEND", "console")

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "0") == "1"
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "no-reply@ocap.local")

# ---- 内容中心（MOD-039/040）----
CONTENT_CRED_ENC_KEY = os.environ.get("CONTENT_CRED_ENC_KEY", "")
CONTENT_CRED_ENC_KEY_PREV = os.environ.get("CONTENT_CRED_ENC_KEY_PREV", "")
CONTENT_MEDIA_PATH_PREFIX = os.environ.get("CONTENT_MEDIA_PATH_PREFIX", "/api/v1")
INVITE_MINIAPP_CODE = os.environ.get("INVITE_MINIAPP_CODE", "0") == "1"
INVITE_WEB_BASE_URL = os.environ.get("INVITE_WEB_BASE_URL", "")
CONTENT_PUBLIC_BASE_URL = os.environ.get("CONTENT_PUBLIC_BASE_URL", "")
if not CONTENT_CRED_ENC_KEY and (DEBUG or os.environ.get("DJANGO_ALLOW_EPHEMERAL_SECRET") == "1"):
    import base64 as _b64
    import secrets as _secrets2

    CONTENT_CRED_ENC_KEY = _b64.b64encode(_secrets2.token_bytes(32)).decode("ascii")
