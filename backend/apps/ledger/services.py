"""台账服务（IFC-111~114、IFC-409/413/417）：追加式入账、作废留痕、账户余额、链式报表生成。"""
from bisect import bisect_left, bisect_right
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.core.audit import AuditActor, AuditService
from apps.core.errors import ApiError

from .models import LedgerAccount, LedgerEntry, LedgerReport

DEFAULT_ACCOUNT_NAME = "第四届业主委员会基本账户"


def _period_range(period_type: str, year: int, quarter: int | None = None) -> tuple[date, date]:
    if period_type == "QUARTER":
        if quarter is None or quarter not in (1, 2, 3, 4):
            raise ApiError("INVALID_VALUE", "季度须为 1~4")
        start = date(year, (quarter - 1) * 3 + 1, 1)
        end = (date(year, quarter * 3 + 1, 1) - timedelta(days=1)) if quarter < 4 \
            else date(year, 12, 31)
    elif period_type == "YEAR":
        start = date(year, 1, 1)
        end = date(year, 12, 31)
    else:
        raise ApiError("INVALID_VALUE", "period_type 不合法")
    return start, end


def _aggregate(start: date, end: date, account: LedgerAccount | None = None) -> tuple[Decimal, Decimal, list]:
    """期间内有效流水合计与明细（ADR-180：账户筛选时附加 account 条件）。"""
    entries = LedgerEntry.objects.filter(status="ACTIVE", occurred_on__gte=start,
                                         occurred_on__lte=end)
    if account is not None:
        entries = entries.filter(account=account)
    total_income = Decimal("0.00")
    total_expense = Decimal("0.00")
    detail = []
    for entry in entries.order_by("occurred_on", "id"):
        detail.append({"direction": entry.direction, "occurred_on": str(entry.occurred_on),
                       "entry_type": entry.entry_type, "summary": entry.summary,
                       "amount": str(entry.amount), "source_type": entry.source_type,
                       "source_id": entry.source_id, "seq": entry.seq})
        if entry.direction == "INCOME":
            total_income += entry.amount
        else:
            total_expense += entry.amount
    return total_income, total_expense, detail


def _opening_balance(start: date, account: LedgerAccount | None = None) -> Decimal:
    """期初 = 期间开始日之前的有效流水累计（Q-FA-02：无初始结存，最早期间为 0）。"""
    entries = LedgerEntry.objects.filter(status="ACTIVE", occurred_on__lt=start)
    if account is not None:
        entries = entries.filter(account=account)
    agg = entries.aggregate(income=Sum("amount", filter=Q(direction="INCOME")),
                            expense=Sum("amount", filter=Q(direction="EXPENSE")))
    return (agg["income"] or Decimal("0.00")) - (agg["expense"] or Decimal("0.00"))


def _totals_by_period(reports, account: LedgerAccount) -> dict[int, tuple[Decimal, Decimal, Decimal, Decimal]]:
    """IFC-418：一次台账扫描按报表周期分桶，返回 {report.id: (收入, 支出, 期初结余, 期末结余)}（ADR-187）。

    期初/期末按账户累计口径计算，供报表列表展示“结余=期末余额”。
    """
    reports = list(reports)
    if not reports:
        return {}
    ranges = {report.id: _period_range(report.period_type, report.year, report.quarter)
              for report in reports}
    start = min(item[0] for item in ranges.values())
    end = max(item[1] for item in ranges.values())
    base = _opening_balance(start, account)
    dates = []
    income_prefix = [Decimal("0.00")]
    expense_prefix = [Decimal("0.00")]
    entries = (LedgerEntry.objects.filter(status="ACTIVE", account=account, occurred_on__gte=start,
                                          occurred_on__lte=end)
               .order_by("occurred_on", "id")
               .values_list("occurred_on", "direction", "amount"))
    for occurred_on, direction, amount in entries.iterator():
        dates.append(occurred_on)
        income_prefix.append(income_prefix[-1] + (amount if direction == "INCOME" else Decimal("0.00")))
        expense_prefix.append(expense_prefix[-1] + (amount if direction == "EXPENSE" else Decimal("0.00")))
    totals = {}
    for report_id, (period_start, period_end) in ranges.items():
        lo = bisect_left(dates, period_start)
        hi = bisect_right(dates, period_end)
        income = income_prefix[hi] - income_prefix[lo]
        expense = expense_prefix[hi] - expense_prefix[lo]
        opening = base + (income_prefix[lo] - income_prefix[0]) - (expense_prefix[lo] - expense_prefix[0])
        totals[report_id] = (income, expense, opening, opening + income - expense)
    return totals


class AccountService:
    """账户解析、余额与最近流水（MOD-192 / REQ-FUNC-336/337/341）。"""

    @staticmethod
    def default_account() -> LedgerAccount:
        account = LedgerAccount.objects.filter(is_default=True).order_by("id").first()
        if account is not None:
            return account
        account = LedgerAccount.objects.filter(name=DEFAULT_ACCOUNT_NAME).order_by("id").first()
        if account is not None:
            return account
        account = LedgerAccount.objects.create(name=DEFAULT_ACCOUNT_NAME, is_default=True)
        return account

    @staticmethod
    def resolve_account(account_id) -> LedgerAccount:
        """单据指定的账户；不存在或停用 → ACCOUNT_UNAVAILABLE（AC-328-04）。"""
        if account_id in (None, ""):
            return AccountService.default_account()
        try:
            account_id = int(account_id)
        except (TypeError, ValueError):
            raise ApiError("INVALID_VALUE", "account_id 不合法") from None
        account = LedgerAccount.objects.filter(id=account_id).first()
        if account is None or account.status != "ENABLED":
            raise ApiError("ACCOUNT_UNAVAILABLE", "账户不可用", 409)
        return account

    @staticmethod
    def balance(account: LedgerAccount) -> Decimal:
        agg = LedgerEntry.objects.filter(account=account, status="ACTIVE").aggregate(
            income=Sum("amount", filter=Q(direction="INCOME")),
            expense=Sum("amount", filter=Q(direction="EXPENSE")))
        return (agg["income"] or Decimal("0.00")) - (agg["expense"] or Decimal("0.00"))

    @staticmethod
    def recent_entries(account: LedgerAccount, limit: int = 10) -> list[LedgerEntry]:
        if limit <= 0:
            return []
        return list(LedgerEntry.objects.filter(account=account, status="ACTIVE")
                    .order_by("-occurred_on", "-id")[:limit])

    @staticmethod
    def trend(account_ids, today: date) -> dict:
        """按发生日计算最近 30 天期末余额以及当月收支，不返回单笔流水。"""
        first = today - timedelta(days=29)
        month = today.replace(day=1)
        start = min(first, month)
        entries = LedgerEntry.objects.filter(account_id__in=account_ids, status="ACTIVE")
        sums = {
            "income": Sum("amount", filter=Q(direction="INCOME")),
            "expense": Sum("amount", filter=Q(direction="EXPENSE")),
        }
        opening = entries.filter(occurred_on__lt=start).aggregate(**sums)
        balance = (opening["income"] or Decimal(0)) - (opening["expense"] or Decimal(0))
        rows = entries.filter(occurred_on__range=(start, today)).values("occurred_on").annotate(**sums).order_by()
        daily = {r["occurred_on"]: r for r in rows}
        income = expense = Decimal(0)
        series = []
        day = start
        while day <= today:
            row = daily.get(day, {})
            received, paid = row.get("income") or 0, row.get("expense") or 0
            balance += received - paid
            if day >= month:
                income += received
                expense += paid
            if day >= first:
                series.append((day, balance))
            day += timedelta(days=1)
        return {"daily": series, "month_income": income, "month_expense": expense}

    @staticmethod
    def summary(*, status: str | None = None, recent: int = 10) -> dict:
        qs = LedgerAccount.objects.all()
        if status == "ENABLED":
            qs = qs.filter(status="ENABLED")
        accounts = []
        for account in qs:
            accounts.append({
                "id": account.id, "name": account.name,
                "account_no": account.account_no or "",
                "status": account.status, "is_default": account.is_default,
                "balance": AccountService.balance(account),
                "recent_entries": AccountService.recent_entries(account, recent),
            })
        total = sum((row["balance"] for row in accounts), Decimal("0.00"))
        return {"total_balance": total, "accounts": accounts}


class LedgerService:
    @staticmethod
    @transaction.atomic
    def post(*, direction, amount, occurred_on, entry_type, summary=None,
             source_type, source_id, seq=0, allow_negative=False,
             account: LedgerAccount | None = None, changed_dates: set[date] | None = None) -> LedgerEntry:
        """写入或覆盖一条台账明细（同一 source 多次 post 会覆盖，不作废旧明细）。
        allow_negative 仅供备用金核销差额使用（多退为负，REQ-FUNC-058）。
        account 为空时归入默认账户；指定账户须存在且启用（IFC-417）。"""
        if direction not in {"INCOME", "EXPENSE"}:
            raise ApiError("INVALID_VALUE", "direction 不合法")
        if amount is None or amount == 0 or (amount < 0 and not allow_negative):
            raise ApiError("INVALID_VALUE", "金额须为正数")
        if account is None or account.status != "ENABLED":
            account = AccountService.resolve_account(getattr(account, "id", None))
        if changed_dates is not None and not changed_dates:
            LedgerService._lock_reports()
        entry, _ = LedgerEntry.objects.update_or_create(
            source_type=source_type, source_id=source_id, seq=seq,
            defaults={"account": account, "direction": direction, "amount": amount,
                      "occurred_on": occurred_on, "entry_type": entry_type,
                      "summary": summary, "status": "ACTIVE"},
        )
        if changed_dates is None:
            LedgerService._mark_reports_stale(occurred_on)
        else:
            # 等整批入账后统一刷新，避免逐行扫描报表。
            changed_dates.add(occurred_on)
        return entry

    @staticmethod
    @transaction.atomic
    def void_import(source_type, source_ids) -> int:
        """整批作废已入账明细，并按实际入账日期一次性重算报表。"""
        LedgerService._lock_reports()
        entries = LedgerEntry.objects.filter(source_type=source_type, source_id__in=source_ids,
                                             status="ACTIVE")
        changed_dates = set(entries.select_for_update().values_list("occurred_on", flat=True))
        if not changed_dates:
            return 0
        count = entries.update(status="VOIDED", voided_at=timezone.now())
        LedgerService.refresh_approved(changed_dates)
        return count

    @staticmethod
    @transaction.atomic
    def void_by_source(source_type, source_id) -> int:
        """作废某来源下所有有效明细，留痕并标记受影响报表过期。"""
        entries = list(LedgerEntry.objects.filter(source_type=source_type, source_id=source_id,
                                                  status="ACTIVE"))
        count = LedgerEntry.objects.filter(id__in=[e.id for e in entries]).update(
            status="VOIDED", voided_at=timezone.now())
        for entry in entries:
            LedgerService._mark_reports_stale(entry.occurred_on)
        return count

    @staticmethod
    def _mark_reports_stale(occurred_on: date) -> None:
        """把覆盖期间及之后的已生成报表标记为过期（ADR-180：后续期间期初需重算）。"""
        for report in LedgerReport.objects.all().only("period_type", "year", "quarter", "stale"):
            _, end = _period_range(report.period_type, report.year, report.quarter)
            if end >= occurred_on and not report.stale:
                LedgerReport.objects.filter(id=report.id).update(stale=True)

    @staticmethod
    def _lock_reports() -> None:
        # 全组织报表共用首个账户行作为事务锁。入账前加锁，避免并发写入外键后再升级锁。
        LedgerAccount.objects.select_for_update().order_by("pk").first()

    @staticmethod
    def refresh_approved(changed_dates: set[date]) -> None:
        """按业务日期补齐季报和年报，每个期间只计算一次。"""
        if not changed_dates:
            return
        periods = {("QUARTER", d.year, (d.month - 1) // 3 + 1) for d in changed_dates}
        periods.update(("YEAR", d.year, None) for d in changed_dates)
        today = timezone.localdate()
        periods = {key for key in periods if _period_range(*key)[0] <= today}
        if periods:
            LedgerService._refresh_periods(periods, min(changed_dates))

    @staticmethod
    @transaction.atomic
    def generate(*, period_type, year, quarter=None,
                 generated_by_type="MEMBER", generated_by_id=None) -> LedgerReport:
        key = (period_type, year, quarter)
        start, _ = _period_range(*key)
        if start > timezone.localdate():
            raise ApiError("PERIOD_NOT_STARTED", "该周期尚未开始", 409)
        LedgerService._lock_reports()
        return LedgerService._refresh_periods({key}, start, generated_by_type, generated_by_id)[key]

    @staticmethod
    def _refresh_periods(periods, since, generated_by_type="SYSTEM", generated_by_id=None):
        targets = set(periods)
        for row in LedgerReport.objects.filter(year__gte=since.year).only(
                "period_type", "year", "quarter", "legacy"):
            key = (row.period_type, row.year, row.quarter)
            if _period_range(*key)[1] < since:
                continue
            if row.legacy and key not in periods:
                if generated_by_type == "SYSTEM":
                    LedgerReport.objects.filter(pk=row.pk).update(stale=True)
                continue
            targets.add(key)

        requested = {}
        for key in sorted(targets, key=lambda k: _period_range(*k)):
            period_type, year, quarter = key
            start, end = _period_range(*key)
            income, expense, detail = _aggregate(start, end)
            opening = _opening_balance(start)
            values = dict(total_income=income, total_expense=expense, balance=income - expense,
                          opening_balance=opening, closing_balance=opening + income - expense,
                          detail=detail, stale=False, generated_at=timezone.now())
            lookup = dict(period_type=period_type, year=year, quarter=quarter)
            if key not in periods:
                LedgerReport.objects.filter(**lookup).update(**values)
                continue
            report, created = LedgerReport.objects.update_or_create(
                **lookup, defaults={**values, "legacy": False, "generated_by_type": generated_by_type,
                                    "generated_by_id": generated_by_id})
            requested[key] = report
            AuditService.record(actor=AuditActor(generated_by_type, generated_by_id or 0,
                                                 f"{generated_by_type}:{generated_by_id}"),
                                action="REPORT_GENERATED", object_type="ledger_report",
                                object_id=str(report.id), result="SUCCESS",
                                detail={**lookup, "created": created})
        return requested

    @staticmethod
    def generate_due(today: date | None = None) -> list[LedgerReport]:
        """自动生成已结束周期的报表（REQ-FUNC-050，幂等）：
        上一个已结束的季度、上一个已结束的年度；尚无报表或报表已过期（stale）才重算。"""
        today = today or date.today()
        prev_year = today.year - 1
        if today.month <= 3:
            quarter_year, quarter = prev_year, 4
        else:
            quarter_year, quarter = today.year, (today.month - 1) // 3
        targets = [("QUARTER", quarter_year, quarter), ("YEAR", prev_year, None)]
        reports = []
        for period_type, year, q in targets:
            existing = LedgerReport.objects.filter(period_type=period_type, year=year,
                                                   quarter=q).first()
            if existing is not None and not existing.stale:
                continue
            reports.append(LedgerService.generate(period_type=period_type, year=year, quarter=q,
                                                  generated_by_type="SYSTEM"))
        return reports
