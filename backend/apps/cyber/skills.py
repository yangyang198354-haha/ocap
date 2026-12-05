"""MOD-402 / IFC-411: explicit read-only business adapters."""
from django.db.models import Q
import re

from .permissions import require_eligible


def title_filter(query):
    terms = re.findall(r"[A-Za-z0-9]{2,30}", query)
    terms += [query[index:index + 2] for index in range(len(query) - 1) if all('\u4e00' <= char <= '\u9fff' for char in query[index:index + 2])]
    condition = Q(pk__in=[])
    for term in list(dict.fromkeys(terms))[:40]:
        condition |= Q(title__icontains=term)
    return condition


def query_skill(user, name, query, limit=20):
    require_eligible(user)
    if not isinstance(query, str) or len(query) > 2000 or not 1 <= limit <= 20:
        raise ValueError("SKILL_INPUT_INVALID")
    # [CODE: backend/apps/content/views_member.py:27]
    if name == "public_info":
        from apps.content.posts import PostService
        rows = PostService.member_queryset().filter(title_filter(query))[:limit]
        return [{"id": row.pk, "title": row.title, "text": PostService.summary(row, 2000), "source_date": str(row.published_at)} for row in rows]
    # [CODE: backend/apps/resolutions/views.py:92]
    if name == "resolutions":
        from apps.resolutions.models import Resolution
        rows = Resolution.objects.filter(Q(status__in=["APPROVED", "REJECTED"]) | Q(status="PENDING", approval_mode="HALF_MAJORITY"))
        return list(rows.filter(title_filter(query)).values("id", "title", "content", "status", "decided_at")[:limit])
    # [CODE: backend/apps/ledger/views.py:169]
    if name == "finance_summary":
        from apps.ledger.models import LedgerReport
        from apps.ledger.views import ReportSerializer
        return ReportSerializer(list(LedgerReport.objects.order_by("-pk")[:limit]), many=True).data
    # [CODE: backend/apps/claims/views.py:235]
    if name == "my_claims":
        from apps.claims.models import Claim
        return list(Claim.objects.filter(submitter=user).values("id", "type", "amount", "reason", "status", "occurred_on")[:limit])
    raise ValueError("SKILL_NOT_ALLOWED")
