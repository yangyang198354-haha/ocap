"""Calendar and domain decisions for member-facing, read-only financial queries."""
import calendar
import re
from datetime import date, timedelta

from .temporal import relative_range

LEDGER_TOOLS = {
    'finance_accounts': '账户余额',
    'finance_transactions': '公开流水',
    'finance_categories': '收支分类',
    'finance_statistics': '收支统计',
    'finance_comparison': '同期对比',
    'finance_ranking': '大额收支',
}
FINANCE_DOMAINS = ('finance_summary', 'my_claims', *LEDGER_TOOLS)
PRIVATE_RECORDS_NOTICE = '只能查询本人提交的报销、借款和结算记录。'
PRIVATE_FIELDS_NOTICE = '仅提供可见的账户余额、公开流水和本人申请，不展示账号、凭证或原始导入资料。'


def shift(day, months, *, month_end=False):
    year, index = divmod(day.year * 12 + day.month - 1 + months, 12)
    last = calendar.monthrange(year, index + 1)[1]
    return date(year, index + 1, last if month_end else min(day.day, last))


def period_for(text, today):
    # Dates outside these closed forms must not silently select all ledger entries.
    text = text.replace('上个月', '上月').replace('这个月', '本月').replace('上个季度', '上季度')
    text = re.sub(r'按月|每月|逐月|月度', '', text)
    rolling = re.search(r'(?:最近|近)([一二两三四五六七八九十\d]+)个?月', text)
    if rolling:
        count = rolling[1].replace('两', '二')
        count = int(count) if count.isdigit() else '〇一二三四五六七八九十'.index(count)
        if not 1 <= count <= 120:
            raise ValueError()
        return shift(today, -count), today
    days = re.findall(r'(?<!\d)(20\d\d)[年-](\d{1,2})[月-](\d{1,2})(?:日|号)?(?!\d)', text)
    if days:
        dates = [date(*map(int, d)) for d in days]
        short_end = re.search(r'(?<=[日号0-9])\s*(?:到|至|~|～)\s*', text)
        if len(days) == 1 and short_end:
            end = re.match(r'(?:(\d{1,2})月)?(\d{1,2})[日号]', text[short_end.end():])
            if end:
                dates.append(date(dates[0].year, int(end[1] or dates[0].month), int(end[2])))
        if len(dates) > 2 or dates[-1] < dates[0] or bool(short_end) != (len(dates) == 2):
            raise ValueError()
        return dates[0], dates[-1]
    range_m = re.search(r'(20\d\d)年(\d{1,2})月(?:至|到|[-~～])(?:(20\d\d)年)?(\d{1,2})月', text)
    if range_m:
        first = date(int(range_m[1]), int(range_m[2]), 1)
        last = date(int(range_m[3] or range_m[1]), int(range_m[4]), 1)
        if first > last:
            raise ValueError()
        return first, shift(last, 0, month_end=True)
    month = (re.search(r'(20\d\d)年(\d{1,2})月', text) or
             re.search(r'(20\d\d)-(\d{1,2})(?!\d)', text))
    if month:
        if len(re.findall(r'\d+月', text)) > 1 or re.search(r'月初|月底|旬|以来|截至|之后|之前', text):
            raise ValueError()
        first = date(int(month[1]), int(month[2]), 1)
        return first, shift(first, 0, month_end=True)
    if re.search(r'20\d\d年\d+(?!\d|季度)', text):
        raise ValueError()
    if '本季度' in text or '上季度' in text:
        first = date(today.year, (today.month - 1)//3 * 3 + 1, 1)
        if '上季度' in text:
            first = shift(first, -3)
        return first, shift(first, 2, month_end=True)
    if '今天' in text or '昨天' in text:
        day = today - timedelta(days=int('昨天' in text))
        return day, day
    if re.search(r'\d+月\d+[日号]|\d+月(?:到|至)|\d+月.*\d+月', text):
        raise ValueError()
    period = relative_range(text, today)
    if period:
        return date.fromisoformat(period['start']), date.fromisoformat(period['end'])
    if re.search(r'20\d{2}年|\d+月|\d+日|半年|季度|上月|本月|近.{1,4}月|截至|以来', text):
        raise ValueError()
    return None


def finance_plan(text, today):
    from .routing import RouteAction, RoutePlan

    def clarify(reason):
        return RoutePlan([RouteAction('clarify', 'identity', clarify=reason)])

    private = re.search(r'报销|预借|借款|核销|结算单', text)
    personal = private and re.search(r'我(?:的|提交|申请|报销|有|借)|本人|自己', text)
    public = re.search(r'收入|支出|收支|入账|花了|花费|开支|流水|总额|账户|账目|财务|报表|年报|季报|公共收益|经营收益|结余|余额', text)
    if re.search(r'凭证原件|原始凭证|银行账号|银行帐号|导入原始|导入批次|银行卡号|账户号', text):
        return clarify(PRIVATE_FIELDS_NOTICE)
    if private and re.search(r'其他人|他人|别人|所有业主|全体业主', text):
        return clarify(PRIVATE_RECORDS_NOTICE)
    if not (personal or public) or re.search(r'前面|刚才|上述|改写|上次|案件|诉讼|起诉|合同纠纷', text):
        return None
    # Only an explicit financial question may add a financial task to a legal plan.
    legal = re.search(r'是否合法|是否合规|符合.{0,64}(?:法规|法律|规定|条例|办法|第[一二三四五六七八九十百\d]+条)|法律依据|违法', text)
    # A right of inspection is a question about the law, not a request to read the ledger.
    disclosure = (re.search(r'公开|公示|查阅|知情权|披露', text) and
                  re.search(r'有权|权利|知情权|义务|应当|必须|能否|可否|是否可以|可以.{0,8}吗|法律依据|法律规定', text))
    if disclosure:
        amount_requested = re.search(r'多少(?:钱|元|笔)|几笔|总计多少|金额是多少|分别是多少|[，,。？；](?:并|另|同时)?(?:请)?(?:列出|统计|查询)', text)
        if not amount_requested or re.search(r'不(?:需要?|要)?(?:查询|列出|提供)|仅(?:问|说明|查询)法律', text):
            return RoutePlan([RouteAction('legal', 'LAW', query=text)])
        legal = True
    if legal and not re.search(r'多少|几笔|明细|账目|流水|统计', text):
        return None
    if personal:
        domain = 'my_claims'
    elif re.search(r'同比|环比', text):
        domain = 'finance_comparison'
    elif re.search(r'最大|最高|最多|排行|排名|前[一二三四五六七八九十\d]+笔|大额', text):
        domain = 'finance_ranking'
    elif re.search(r'分类|科目|按类型|各类|构成', text):
        domain = 'finance_categories'
    elif re.search(r'流水|逐笔|明细|哪几笔|每笔', text):
        domain = 'finance_transactions'
    elif re.search(r'账户|余额|结余', text) and not re.search(r'报表|收入|支出|收支|期初|期末', text):
        domain = 'finance_accounts'
    elif re.search(r'期初|期末|账户|余额|结余', text) and '报表' not in text:
        domain = 'finance_statistics'
    elif re.search(r'报表|年报|季报', text) or not re.search(r'收入|支出|收支|入账|花了|花费|开支|收益|趋势|统计', text):
        domain = 'finance_summary'
    else:
        domain = 'finance_statistics'

    try:
        period = period_for(text, today)
    except ValueError:
        return clarify('请指定有效的起止日期，例如 2025年2月1日至2025年2月28日。')
    if domain == 'finance_transactions' and re.search('报表|年报|季报', text) and not period:
        return clarify('请指定需要查看明细的报表年份或季度。')
    if domain == 'finance_comparison' and (not period or ('同比' in text and '环比' in text)):
        return clarify('请指定一个对比期间，并选择同比或环比。')
    if domain == 'finance_comparison' and period[0] <= today < period[1]:
        period = period[0], today
    if domain == 'finance_summary' and '账户' in text:
        domain = 'finance_statistics'
    if period and domain == 'finance_accounts':
        domain = 'finance_statistics'
    time = dict(start=period[0].isoformat(), end=period[1].isoformat()) if period else None
    actions = [RouteAction('search', domain, query=text, time=time, task_id='t1')]
    if not personal:
        topic = re.split(r'[，,。？?；;]', text)[0]
        if '决议' in text or '表决' in text:
            actions.append(RouteAction('search', 'resolutions', query=topic, time=time, task_id='t2'))
        if '公告' in text or '通知' in text:
            actions.append(RouteAction('search', 'public_info', query=topic, time=time, task_id=f't{len(actions)+1}'))
        if legal:
            actions.append(RouteAction('legal', 'LAW', query=text, task_id=f't{len(actions)+1}',
                                       depends_on=[a.task_id for a in actions], on_failure='continue'))
    return RoutePlan(actions)
