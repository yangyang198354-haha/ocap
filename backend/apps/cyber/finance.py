"""Read-only finance expert. Only public ledger fields and the submitter's own claims."""
import json
import re
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from apps.claims.models import Claim
from apps.core.money import money
from apps.core.config import SystemConfig
from apps.ledger.models import LedgerAccount, LedgerReport
from apps.ledger.views import PublicEntrySerializer, member_entries, report_detail
from .expert_contract import digest
from .finance_intent import LEDGER_TOOLS, shift

ZERO = Decimal('0.00')
NO_RECORDS = '财务：没有匹配的可见记录，无法确认金额。请核对期间、启用账户或公开收支分类。'
DIRECTIONS = {'INCOME': '收入', 'EXPENSE': '支出'}
DEFAULT_LIMIT = 10
MAX_ROWS = 20


def _limit(query, default):
    number = re.search(r'([一二两三四五六七八九十\d]+)(?:笔|条|名)', query)
    if not number:
        return default
    raw = number[1].replace('两', '二')
    if raw.isdigit():
        return min(MAX_ROWS, max(1, int(raw)))
    if len(raw) == 1:
        return '〇一二三四五六七八九十'.index(raw)
    if raw.startswith('十') and len(raw) == 2:
        return 10 + '〇一二三四五六七八九十'.index(raw[1])
    return MAX_ROWS


def _scope(query):
    """Resolve names from public fields only. Never filter on a concealed expense reason."""
    accounts = list(LedgerAccount.objects.filter(status='ENABLED').values_list('pk', 'name'))
    matches = [(pk, name) for pk, name in accounts if name and name in query]
    matches = [(pk, name) for pk, name in matches if not any(name != other and name in other for _, other in matches)]
    if len(matches) > 1:
        return None
    if not matches and '账户' in query:
        generic = re.sub(r'^(?:请问|查询|查看|小区|目前|现在|有多少|各个|各|所有|全部|分|按|启用|资金|银行|的|20\d\d年|第?[一二三四\d]季度|\d+月|今年|去年|本月|上月)*', '', query)
        if not generic.startswith('账户'):
            return None
    return matches[0][0] if matches else 0


def _filters(query, account, domain):
    if account:
        query = query.replace(LedgerAccount.objects.get(pk=account).name, '')
    income = bool(re.search(r'收入|进账|收益', query))
    expense = bool(re.search(r'支出|花费|花了|开支|付了', query))
    direction = '' if income == expense or '收支' in query else ('INCOME' if income else 'EXPENSE')
    if domain == 'finance_accounts':
        return '', ''
    # The entry stores the posted category, including legacy categories no longer enabled.
    names = member_entries().order_by().values_list('entry_type', flat=True).distinct()
    candidates = [name for name in names if len(name) >= 2 and name in query and name not in ('收入','支出')]
    exact = [name for name in candidates if not any(name != other and name in other for other in candidates)]
    if len(exact) > 1:
        return None
    if exact:
        return direction, exact[0]
    # Older imports may only identify the purpose in the member-visible summary.
    topic = re.search(r'停车费|车位费|电梯维修|保洁|广告费|物业费|水费|电费|绿化|租金|充电费|公共收益|经营收益',query)
    if topic:
        return direction, '~' + topic[0]
    # Avoid substituting a community total when asked about a specific purpose.
    if re.search(r'停车|车位|电梯|保洁|广告|物业费|水费|电费|绿化|维修|门禁|租金|充电|装修|安保|消防|保安|[一-龥]{2}费(?:用)?(?:收入|支出)|(?:分类|科目)[：:]', query):
        return None
    return direction, ''


def _previous(start, end, mode):
    if mode == '同比':
        return shift(start, -12), shift(end, -12, month_end=end == shift(end, 0, month_end=True))
    if start.day == 1:
        months = (end.year - start.year) * 12 + end.month - start.month + 1
        if end == shift(end, 0, month_end=True):
            return shift(start, -months), start - timedelta(days=1)
        if months == 1:
            return shift(start, -1), shift(end, -1)
        if start.month in (1, 4, 7, 10) and months <= 3:
            return shift(start, -3), shift(end, -3)
    return start - (end - start) - timedelta(days=1), start - timedelta(days=1)


def _sums(qs):
    row = qs.aggregate(income=Sum('amount', filter=Q(direction='INCOME')),
                       expense=Sum('amount', filter=Q(direction='EXPENSE')), count=Count('pk'))
    return row['income'] or ZERO, row['expense'] or ZERO, row['count']


def _totals(inc, exp, direction=''):
    if direction:
        return f'{DIRECTIONS[direction]} {money(inc if direction == "INCOME" else exp)} 元'
    return f'收入 {money(inc)} 元，支出 {money(exp)} 元，净额 {money(inc-exp)} 元'


def _compare(qs, start, end, mode, direction):
    previous, last = _previous(start, end, mode)
    current = _sums(qs.filter(occurred_on__range=(start, end)))
    base = _sums(qs.filter(occurred_on__range=(previous, last)))
    if not current[2] and not base[2]:
        return []
    lines = [f'{mode}基期 {previous} 至 {last}']
    for i, key in enumerate(DIRECTIONS):
        if direction and direction != key:
            continue
        now, old = current[i], base[i]
        rate = (f'变动率 {money((now-old)*100/old)}%' if old > 0
                else '基期为零或负数，不计算变动率')
        if not current[2] or not base[2]:
            known = f'本期 {money(now)} 元，基期' if current[2] else f'基期 {money(old)} 元，本期'
            lines.append(f'{DIRECTIONS[key]}{known}没有匹配流水，无法计算差额或变动率。')
            continue
        lines.append(f'{DIRECTIONS[key]}本期 {money(now)} 元，基期 {money(old)} 元，差额 {money(now-old)} 元，{rate}。')
    return lines


def _details(qs, ranking, limit):
    count = qs.count()
    if not count:
        return []
    order = ('-amount', '-occurred_on', '-pk') if ranking else ('-occurred_on', '-pk')
    rows = PublicEntrySerializer(qs.order_by(*order)[:limit], True, {}).data
    order_label = '按金额降序' if ranking else '按日期倒序'
    lines = [f'共 {count} 笔，{order_label}列出前 {len(rows)} 笔。']
    for i, row in enumerate(rows, 1):
        summary = f'，{row["summary"][:60]}' if row['summary'] else ''
        lines.append(f'{i}. {row["occurred_on"]} {row["account_name"]} {row["entry_type"]} '
                     f'{DIRECTIONS[row["direction"]]} {row["amount"]} 元{summary}')
    return lines


def _grouped(qs, monthly):
    if monthly:
        groups = qs.annotate(month=TruncMonth('occurred_on')).values('month', 'direction')
        order = ('-month', 'direction')
    else:
        groups = qs.values('entry_type', 'direction')
        order = ('-total', 'entry_type', 'direction')
    rows = list(groups.annotate(total=Sum('amount'), count=Count('pk')).order_by(*order)[:MAX_ROWS+1])
    lines = []
    for row in rows[:MAX_ROWS]:
        label = row['month'].strftime('%Y-%m') if monthly else row['entry_type']
        lines.append(f'{label} · {DIRECTIONS[row["direction"]]} {money(row["total"])} 元（{row["count"]} 笔）')
    if len(rows) > MAX_ROWS:
        lines.append(f'仅展示前 {MAX_ROWS} 组，请缩小期间查询其余分组。')
    return lines


def _accounts(account, lock):
    qs = LedgerAccount.objects.filter(status='ENABLED').order_by('pk')
    if account:
        qs = qs.filter(pk=account)
    if lock:
        qs = qs.select_for_update()
    names = list(qs.values_list('pk','name')[:MAX_ROWS+1])
    rows = member_entries().filter(account_id__in=[pk for pk,_ in names]).values('account_id').annotate(
        income=Sum('amount', filter=Q(direction='INCOME')),
        expense=Sum('amount', filter=Q(direction='EXPENSE'))).order_by()
    balances = {r['account_id']:(r['income'] or ZERO)-(r['expense'] or ZERO) for r in rows}
    lines = [f'{name}余额 {money(balances.get(pk,ZERO))} 元' for pk,name in names[:MAX_ROWS]]
    if len(names) > MAX_ROWS:
        lines.append(f'仅列出前 {MAX_ROWS} 个启用账户。')
    elif lines:
        lines.append(f'启用账户合计 {money(sum(balances.values(), ZERO))} 元。')
    return lines


def _loans(user, start, end):
    # A pending settlement already has a settlement_id. Only approval closes the advance.
    qs = Claim.objects.filter(submitter=user, type='ADVANCE', status='APPROVED')
    cleared = Claim.objects.filter(type='SETTLEMENT', status='APPROVED',
                                   pk__in=qs.values('settlement_id')).values('pk')
    qs = qs.exclude(settlement_id__in=cleared)
    if start:
        qs = qs.filter(occurred_on__gte=start)
    if end:
        qs = qs.filter(occurred_on__lte=end)
    row = qs.aggregate(count=Count('pk'), total=Sum('amount'))
    return [f'本人已审批通过且未完成核销的借款 {row["count"]} 笔，合计 {money(row["total"])} 元。']


def _report_details(start, end, direction, limit, lock):
    # Only the member-visible snapshot, never source IDs or historical import rows.
    from .temporal import report_period
    if not (start and end):
        return []
    qs = LedgerReport.objects.filter(year=start.year)
    if lock:
        qs = qs.select_for_update()
    report = next((r for r in qs.order_by('-pk') if report_period(r) == (start,end)), None)
    if not report:
        return []
    snapshot = report_detail(report)
    if not isinstance(snapshot['detail'], list):
        return []
    rows = [row for row in snapshot['detail'] if isinstance(row,dict)
            and row.get('direction') in DIRECTIONS and (not direction or row['direction']==direction)]
    if not rows:
        return []
    lines = [f'报表 #{report.pk} 共 {len(rows)} 笔，列出前 {min(limit,len(rows))} 笔。']
    if report.stale:
        lines.append('报表已过期，当前流水可能已变化。')
    for row in rows[:limit]:
        summary = str(row.get('summary') or '')[:60]
        lines.append(f'{row.get("occurred_on") or ""} {row.get("entry_type") or ""} '
                     f'{DIRECTIONS[row["direction"]]} {money(row["amount"])} 元 {summary}'.strip())
    return lines


def _render(user, name, params, lock=False):
    first, last, account, direction, category, mode, limit = params
    if (type(account) is not int or not 0 <= account < 2**63 or direction not in ('', *DIRECTIONS)
            or not isinstance(category,str) or len(category)>32 or type(limit) is not int
            or not 1 <= limit <= MAX_ROWS or mode not in ('','同比','环比','monthly','balance','by_account','report','categories')):
        raise ValueError()
    start = date.fromisoformat(first) if first else None
    end = date.fromisoformat(last) if last else None
    if name == 'my_claims':
        return _loans(user, start, end)
    if name == 'finance_transactions' and mode == 'report':
        return _report_details(start, end, direction, limit, lock)
    if name == 'finance_accounts':
        return _accounts(account, lock)
    qs = member_entries()
    if account:
        qs = qs.filter(account_id=account)
    if category.startswith('~'):
        term = category[1:]
        visible = Q() if SystemConfig.get('report.show_expense_reason') else Q(direction='INCOME')
        qs = qs.filter(Q(entry_type__icontains=term) | (visible & Q(summary__icontains=term)))
    elif category:
        qs = qs.filter(entry_type=category)
    if direction:
        qs = qs.filter(direction=direction)
    if lock:
        qs = qs.select_for_update()
    if name == 'finance_comparison':
        if not (start and end and mode in ('同比', '环比')):
            raise ValueError()
        return _compare(qs, start, end, mode, direction)
    period = qs
    if start:
        period = period.filter(occurred_on__gte=start)
    if end:
        period = period.filter(occurred_on__lte=end)
    if name in ('finance_transactions','finance_ranking'):
        return _details(period, name=='finance_ranking', limit)
    if name == 'finance_categories':
        return _grouped(period, False)
    inc, exp, count = _sums(period)
    if not count and mode != 'balance':
        return []
    lines = [f'合计 {count} 笔，{_totals(inc, exp, direction)}。']
    if mode == 'monthly':
        lines.extend(_grouped(period, True))
    elif mode == 'categories':
        lines.extend(_grouped(period, False))
    elif mode == 'by_account':
        rows = period.values('account__name','account_id').annotate(
            income=Sum('amount', filter=Q(direction='INCOME')),
            expense=Sum('amount', filter=Q(direction='EXPENSE'))).order_by('account_id')[:MAX_ROWS+1]
        lines.extend(f'{r["account__name"]}：{_totals(r["income"] or ZERO,r["expense"] or ZERO,direction)}'
                     for r in rows[:MAX_ROWS])
        if len(rows) > MAX_ROWS:
            lines.append(f'仅展示前 {MAX_ROWS} 个账户。')
    elif mode == 'balance' and not category and not direction:
        before = _sums(qs.filter(occurred_on__lt=start)) if start else (ZERO,ZERO,0)
        opening = before[0]-before[1]
        lines.append(f'期初余额 {money(opening)} 元，期末余额 {money(opening+inc-exp)} 元。')
    return lines


def query_rows(user, name, query, start, end):
    from .permissions import require_eligible
    require_eligible(user)
    if name not in (*LEDGER_TOOLS, 'my_claims'):
        raise ValueError('SKILL_NOT_ALLOWED')
    account = 0 if name == 'my_claims' else _scope(query)
    if account is None:
        return []
    filters = ('','') if name == 'my_claims' else _filters(query, account, name)
    if filters is None:
        return []
    direction, category = filters
    mode = ''
    if name == 'finance_transactions' and re.search('报表|季报|年报', query) and not account:
        if category:
            return []
        mode = 'report'
    elif name == 'finance_comparison':
        if not start or not end:
            return []
        mode = '环比' if '环比' in query else '同比'
        today = timezone.localdate()
        if start > today:
            return []
        end = min(end, today)
    elif name == 'finance_statistics':
        if re.search(r'按月|每月|逐月|趋势', query):
            mode = 'monthly'
        elif re.search(r'余额|结余', query):
            mode = 'balance'
        elif re.search(r'各.*账户|按账户|分账户', query):
            mode = 'by_account'
        elif re.search(r'具体|构成|分项|分布|花在哪|用在哪|去了哪里|用到哪', query):
            mode = 'categories'
    limit = _limit(query, 5 if name=='finance_ranking' else DEFAULT_LIMIT)
    params = [str(start) if start else '', str(end) if end else '', account, direction, category, mode, limit]
    return _snapshot(user, name, params)


def _snapshot(user, name, params, lock=False):
    lines = _render(user, name, params, lock)
    if not lines:
        return []
    first, last, account, direction, category, mode, _ = params
    label = LEDGER_TOOLS.get(name, '本人借款')
    scope = '启用账户' if name != 'my_claims' else '本人提交'
    if mode == 'report':
        scope = '报表快照'
    if account:
        scope = LedgerAccount.objects.get(pk=account, status='ENABLED').name
    period = f'{first or "起始"} 至 {last or "当前"}' if first or last else '全部期间'
    topic = f'公开分类或事由包含“{category[1:]}”' if category.startswith('~') else category
    heading = ' · '.join(x for x in (label,scope,period,topic,DIRECTIONS.get(direction)) if x)
    text = '\n'.join([heading,*lines])
    # Only canonical public selectors are replayable, never the original free-text query.
    locator = 'F1:' + json.dumps(params,ensure_ascii=False,separators=(',',':'))
    owner = user.pk if name=='my_claims' else None
    return [dict(id=1, title=label, text=text, locator=locator,
                 version=digest([owner, name, locator, text])[:24])]


def reference(name, row):
    return dict(source_id=f'biz:{name}:1:{row["version"]}', kind=name, locator=row['locator'],
                source_date=None, title=row['title'], url=None)


def validate(user, source, *, lock):
    try:
        name, locator = source['kind'], source['locator']
        if name not in (*LEDGER_TOOLS,'my_claims') or len(locator)>256 or not locator.startswith('F1:'):
            raise ValueError()
        params = json.loads(locator[3:])
        if not isinstance(params, list) or len(params)!=7:
            raise ValueError()
        rows = _snapshot(user, name, params, lock)
        if not rows or reference(name, rows[0]) != source:
            raise ValueError()
    except (ValueError, TypeError, KeyError, OverflowError, LedgerAccount.DoesNotExist):
        raise ValueError('SOURCE_REVOKED') from None


def material_text(domain, row):
    if 'locator' in row:
        return row['text']
    if domain == 'my_claims':
        return (f'本人{dict(Claim.TYPES)[row["type"]]} · {row["occurred_on"] or "未填写发生日"} · '
                f'{money(row["amount"])} 元 · {dict(Claim.STATUSES)[row["status"]]}')
    label = f'{row["year"]}年' + (f'第{row["quarter"]}季度' if row['quarter'] else '年度')
    lines = [f'{label}报表：收入 {row["total_income"]} 元，支出 {row["total_expense"]} 元，'
             f'收支差额 {row["balance"]} 元。']
    for field, title in [('opening_balance','期初余额'),('closing_balance','期末余额')]:
        if row[field] is not None:
            lines.append(f'{title} {row[field]} 元。')
    if row['stale']:
        lines.append('报表已过期，请核对最新流水。')
    return ''.join(lines)


def answer(item):
    """Use exact database facts through the same evidence, privacy and audit gates."""
    from .evidence import packet
    from .expert_contract import CHECKS, audit_result, parse
    proof = packet(item['materials'])
    claims = []
    for i, source in enumerate(proof['sources'][:16], 1):
        quotes = source['quotes']
        claims.append(dict(id=f'c{i}', kind='document_record',
                           text=''.join(q['text'] for q in quotes), quote_refs=[q['id'] for q in quotes]))
    text = '\n\n'.join(c['text'] for c in claims)
    partial = item.get('partial') or proof['omitted'] or len(claims) < len(proof['sources'])
    if partial:
        claims[-1]['text'] += '\n仅列出部分记录，请缩小时间范围。'
        text = '\n\n'.join(c['text'] for c in claims)
    raw = dict(answer=text, status='partial' if partial else 'complete', claims=claims,
               gaps=[], fact_requests=[], checks=dict.fromkeys(CHECKS, True))
    contract = parse(json.dumps(raw,ensure_ascii=False), proof)
    item.update(text=text, answered=True, evidence_packet=proof, contract=contract,
                contract_facts=audit_result(contract, proof))
    return text
