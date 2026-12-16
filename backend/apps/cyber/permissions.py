"""MOD-401: re-read account and membership eligibility on every use."""
import re

from apps.accounts.models import User
from apps.core.errors import ApiError


def eligible(user):
    # [CODE: backend/apps/residency/models.py:8] HEAD is a property-owner role.
    if not isinstance(user, User):
        return False
    current = User.objects.filter(pk=user.pk, status="ACTIVE", memberships__ended_at__isnull=True,
                                  memberships__role__in=["HEAD", "OWNER", "RESIDENT"]).values("phone").first()
    return bool(current and re.fullmatch(r"1[3-9]\d{9}", current["phone"] or ""))


def require_eligible(user):
    if not eligible(user):
        raise ApiError("CYBER_INELIGIBLE", "请先绑定手机号并完成有效业主或同住人认证", 403)
