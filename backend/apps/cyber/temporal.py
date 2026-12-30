"""Calendar boundaries shared by routing and financial evidence adapters."""
import calendar
import re
from datetime import date


def committee_activity(text):
    """Only broad work summaries. Keep specific subjects on the normal search path."""
    return bool(re.search(r'业委会|业主委员会', text)
                and re.search(r'做了?(?:些?什么|哪些|啥)|干了?(?:什么|哪些|啥)|工作(?:情况|总结|动态|进展)|有哪些工作', text)
                and not re.search(r'诉讼|案件|合法|违法|法规|合同|财务|表决|决议|报销|维修|选举|退场', text))


def relative_range(text, today):
    """Resolve an unambiguous common period; complex expressions stay with routing."""
    years = set(re.findall(r'(?<!\d)(20\d{2})年', text))
    month_match = re.search(r'(?<!\d)(\d{1,2})月(初|中旬|下旬|底|份)?', text)
    if month_match and not years and not re.search(r'\d日|\d{4}-\d{2}-\d{2}', text):
        month = int(month_match.group(1))
        if 1 <= month <= 12:
            year = int(next(iter(years))) if years else today.year
            if '去年' in text:
                year -= 1
            elif '前年' in text:
                year -= 2
            last = calendar.monthrange(year, month)[1]
            part = month_match.group(2)
            if part == '初':
                start, end = date(year, month, 1), date(year, month, min(10, last))
            elif part == '中旬':
                start, end = date(year, month, 11), date(year, month, min(20, last))
            elif part in ('下旬', '底'):
                start, end = date(year, month, 21), date(year, month, last)
            else:
                start, end = date(year, month, 1), date(year, month, last)
            return {'start': start.isoformat(), 'end': end.isoformat()}
    # Never widen a more specific or open-ended expression to a whole year.
    other_month = text.replace('最近三个月', '').replace('近三个月', '').replace('本月', '').replace('上月', '')
    if '月' in other_month or any(word in text for word in ('半年', '以来', '之前', '之后', '年起', '截至')):
        return None
    if years and any(word in text for word in ('前年', '去年', '今年', '本月', '上月', '近三个月')):
        return None
    if re.search(r'\d月|\d日|\d{4}-\d{2}-\d{2}', text) or len(re.findall(r'第?([一二三四1234])季度', text)) > 1:
        return None
    if len(years) > 1 or sum(word in text for word in ('前年', '去年', '今年', '本月', '上月', '近三个月')) > 1:
        return None
    year = int(next(iter(years))) if years else today.year
    if '前年' in text:
        year -= 2
    elif '去年' in text:
        year -= 1
    quarter = re.search(r'第?([一二三四1234])季度', text)
    if quarter:
        number = int(quarter[1]) if quarter[1].isdigit() else '一二三四'.index(quarter[1]) + 1
        month = number * 3
        start, end = date(year, month - 2, 1), date(year, month, calendar.monthrange(year, month)[1])
    elif '最近三个月' in text or '近三个月' in text:
        index = today.year * 12 + today.month - 1 - 3
        year, month = divmod(index, 12)
        start, end = date(year, month + 1, min(today.day, calendar.monthrange(year, month + 1)[1])), today
    elif '本月' in text or '上月' in text:
        index = today.year * 12 + today.month - 1 - int('上月' in text)
        year, month = divmod(index, 12)
        start, end = date(year, month + 1, 1), date(year, month + 1, calendar.monthrange(year, month + 1)[1])
    elif years or any(word in text for word in ('前年', '去年', '今年')):
        start, end = date(year, 1, 1), date(year, 12, 31)
    else:
        return None
    return {'start': start.isoformat(), 'end': end.isoformat()}


def report_period(report):
    if report.period_type == 'YEAR':
        return date(report.year, 1, 1), date(report.year, 12, 31)
    if report.period_type != 'QUARTER' or report.quarter not in (1, 2, 3, 4):
        raise ValueError('REPORT_PERIOD_INVALID')
    month = report.quarter * 3
    return date(report.year, month - 2, 1), date(report.year, month, calendar.monthrange(report.year, month)[1])


def report_evidence(report):
    from apps.ledger.views import ReportSerializer
    start, end = report_period(report)
    return {**ReportSerializer(report).data[0], 'period_start': start.isoformat(), 'period_end': end.isoformat(),
            'period_notice': '金额为完整报表期间金额；不得按重叠天数折算或当作其他查询区间金额。年度与季度报表可能重叠，不得重复相加。'}
