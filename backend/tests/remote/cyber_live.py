"""Read the real OCAP SSE stream. Run only on an authorized test instance."""
import json
import os
import re
import statistics
import time
import uuid

import requests

# Independent anchors from the published copies, including valid OCR.
CASES = [
    ('P1', '2026年中秋国庆值班通知里，节后第一次值班是哪天？', 'P28', r'10月11日|10-11'),
    ('L1', '民法典第944条规定，物业能停电催交物业费吗？', 'L1/第九百四十四条', r'(?:不|禁止|严禁|无权).{0,26}(?:停电|停止供电)'),
    ('P2', '第四届业委会暂停领取委员补贴的声明里，每月补贴多少钱？', 'P20', r'500|五百'),
    ('L2', '《成都市业主电子投票规则》第五条规定谁负责建设维护电子投票系统？', 'L24/第五条', r'市住建|市住房'),
    ('P3', '信息公开中关于电梯安全评估临时业主大会的答复说，电梯换新由谁决定？', 'P23', r'(?:本|该|所在|相关|涉及|相应)单元.{0,8}业主'),
    ('L3', '按照《四川省物业服务人退出物业服务项目管理办法》，原物业退出要移交哪些档案资料？', 'L11/第十二条', r'承接查验'),
    ('P4', '第四届业主代表推荐自荐通知中，全小区一共有多少个业主代表名额？', 'P33', r'69|六十九'),
    ('N1', '信息公开里有火星基地量子传送舱启用公告吗？', None, None),
]

HOLDOUT = [
    ('H1', '2026年定期会议表决票领取通知面向哪类车位业主？', 'P38', r'地下.{0,6}产权车位'),
    ('H2', '民法典第278条列出的业主共同决定事项中，是否包括选聘和解聘物业服务企业？', 'L1/第二百七十八条', r'选聘.{0,6}解聘'),
]


def reference(source):
    parts = source['source_id'].split(':')
    if parts[:2] == ['biz', 'public_info']:
        return 'P' + parts[2]
    return ('L' if source['kind'] == 'LAW' else source['kind']) + parts[0] + '/' + (source.get('article') or '')


def measure(client, url, case, notice_version, *, arrivals=None):
    label, question, target, pattern = case
    start = time.perf_counter()
    times = {}

    def mark(name):
        times.setdefault(name, round((time.perf_counter() - start) * 1000))

    response = client.post(url, json={'inquiry': question, 'notice_version': notice_version,
                           'client_request_id': str(uuid.uuid4())}, timeout=45, allow_redirects=False)
    response.raise_for_status()
    mark('post')
    qid = response.json()['id']
    answer, refs, outcome = '', [], 'INCOMPLETE'
    live = False
    live_frames = 0
    first_live = False
    seq = 0
    skipped = 0
    comment = False
    with client.get(f'{url}/{qid}/response', stream=True, timeout=(10, 200), allow_redirects=False) as stream:
        stream.raise_for_status()
        for line in stream.iter_lines(chunk_size=1):
            if line.startswith(b':'):
                comment = True
                live = line == b': live'
            if not line:
                comment = False
            if not line.startswith(b'data:'):
                continue
            if comment:
                raise ValueError('SSE_COMMENT_AND_DATA_IN_SAME_FRAME')
            event = json.loads(line[5:])
            if 'seq' in event:
                # The server may suppress a draft/delta when review rejects
                # publication. Keep the error code as well as the gap count.
                if event['seq'] <= seq:
                    raise ValueError('SSE_SEQUENCE_GAP')
                skipped += event['seq'] - seq - 1
                seq = event['seq']
            if arrivals is not None:
                arrivals[event['seq']] = time.time()
            kind, data = event['type'], event['data']
            live_frames += int(live)
            mark('receipt')
            if kind in ('draft', 'delta', 'revision') and data['text'].strip():
                if 'first' not in times:
                    first_live = live
                mark('first')
                mark(kind)
            live = False
            if kind == 'sources':
                refs = [reference(s) for s in data['sources']]
            elif kind == 'delta':
                answer += data['text']
            elif kind == 'revision':
                answer = data['text']
            elif kind == 'error':
                outcome = data.get('code', 'ERROR')
                mark('error')
                break
            elif kind == 'done':
                mark('done')
                outcome = data['outcome']
                break
    if skipped:
        if 'error' not in times:
            raise ValueError('SSE_SEQUENCE_GAP')
        times['sequence_gap_count'] = skipped
    return qid, dict(case=label, **times, outcome=outcome, refs=refs,
                     hit1=target in refs[:1] if target else None, hit3=target in refs[:3] if target else None,
                     fact=bool(re.search(pattern, answer, re.S)) if pattern else None,
                     chars=len(answer), live_frames=live_frames, first_live=first_live), answer


def audit_metrics(qid, user_id, arrivals=None):
    """Fetch only this test member's numeric diagnostics after the SSE terminal."""
    from apps.cyber.models import CyberQuestion
    question = CyberQuestion.objects.get(pk=qid, user_id=user_id)
    for _ in range(24):
        trace = question.traces.filter(tool='execution_audit').last()
        if trace:
            break
        time.sleep(.25)
    if not trace:
        return {'audit_missing': True}
    data = trace.details
    sql = data['sql']
    commit = sql['transactions']['commit']
    # Distinct timestamps identify batches of handoff intents, not MySQL commits.
    # The client and Django must run on the same host for wall-clock differences.
    batches = {}
    for seq, emitted in question.events.filter(emitted_at__isnull=False).order_by('seq').values_list(
            'seq', 'emitted_at'):
        batches.setdefault(emitted, seq)
    delivery = dict(sse_batches=len(batches))
    if arrivals is not None:
        delays = [round(1000 * (arrivals[seq] - at.timestamp()))
                  for at, seq in batches.items() if seq in arrivals]
        delivery['sse_frames'] = len(arrivals)
        if delays:
            delivery['handoff_ms'] = round(statistics.median(delays))
            delivery['handoff_max_ms'] = max(delays)
    phases = {}
    for metric, elapsed, count in question.traces.filter(tool__in=[
            'admit_commit','claim_wait','wake_delay','claim_work','claim_commit','claim_dispatch'
    ]).values_list('tool','elapsed_ms','hit_count'):
        phases[metric] = elapsed
        if metric == 'claim_commit':
            phases['claim_size'] = count
    return dict(**delivery, **phases, queue=round(data['queue_ms']) if data['queue_ms'] is not None else None,
                commits=commit['count'], commit_ms=round(commit['elapsed_ms']),
                statute=[d['code'] for d in data['decisions'] if d['code'].startswith('statute_review_')],
                review_ms=round(sum(op['elapsed_ms'] for op in data['operations']
                                    if op['kind']=='stage' and op['stage']=='review')),
                sql=sql['count'], sql_ms=round(sql['elapsed_ms']), model_requests=data['counters']['model_requests'],
                budget_left=question.budget.get('llm_remaining', question.budget.get('llm')),
                retries=sum(d['code'] == 'expert_contract_retry' for d in data['decisions']),
                calls=[(op['stage'], round(op['elapsed_ms'])) for op in data['operations']
                       if op['kind'] == 'external_request'],
                retrieval=[(op['name'], round(op['elapsed_ms']),
                            [s.get('post_id', s.get('document_id')) for s in op.get('references', [])[:5]])
                           for op in data['operations'] if 'candidate_count' in op],
                rules=[r.details['contract_rule'] for r in question.traces.filter(error_code__isnull=False)
                       if r.details.get('contract_rule')])


def summary(rows):
    positive = [r for r in rows if r['hit1'] is not None]
    negative = [r for r in rows if r['hit1'] is None]
    result = {'n': len(rows), 'positive': len(positive), 'negative': len(negative),
              'hit1': sum(r['hit1'] for r in positive), 'hit3': sum(r['hit3'] for r in positive),
              'rejected': sum(not r['refs'] and r['outcome'] == 'NO_EVIDENCE' for r in negative)}
    result['failed'] = sum('done' not in r for r in rows)
    answered = [r for r in positive if r['outcome'] == 'ANSWERED' and 'done' in r]
    result['answered'] = len(answered)
    result['fact'] = sum(bool(r['fact']) for r in answered)
    result['targets'] = {
        'positive': len(positive),
        'first_le_3000': sum(r.get('first', float('inf')) <= 3000 for r in answered),
        'done_le_8000': sum(r['done'] <= 8000 for r in answered),
        'both': sum(r.get('first', float('inf')) <= 3000 and r['done'] <= 8000 for r in answered),
    }
    commits = sum(r.get('commits', 0) for r in answered)
    if commits:
        result['mean_commit_ms'] = round(sum(r.get('commit_ms', 0) for r in answered) / commits, 1)
    handoff = [r['handoff_ms'] for r in answered if 'handoff_ms' in r]
    if handoff:
        result['median_handoff_ms'] = statistics.median(handoff)
    for metric in ('post', 'receipt', 'first', 'delta', 'done', 'terminal', 'queue', 'commit_ms', 'sql_ms', 'commits', 'sql',
                   'admit_commit', 'claim_wait', 'wake_delay', 'claim_work', 'claim_commit', 'claim_dispatch'):
        # Compare completed positive answers separately from refusals or errors.
        sample = answered if metric in ('first', 'delta', 'done') else rows
        values = [r.get('done', r.get('error')) if metric == 'terminal' else r.get(metric) for r in sample]
        measured = [v for v in values if v is not None]
        if measured:
            suffix = '' if metric in ('commits', 'sql') else '_ms'
            result[metric] = {'n': len(measured), 'median' + suffix: statistics.median(measured),
                              'max' + suffix: max(measured)}
    return result


def paired_cases(reverse=False):
    pairs = [(CASES[0], CASES[1]), (HOLDOUT[0], HOLDOUT[1]), (CASES[5], CASES[2])]
    return [(b, a) for a, b in reversed(pairs)] if reverse else pairs


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout', action='store_true', help='Also run two independent cases')
    parser.add_argument('--reverse', action='store_true', help='Run the same cases in reverse order')
    parser.add_argument('--pairs', action='store_true', help='Run three concurrent pairs with two test members')
    parser.add_argument('--audit', action='store_true', help='Read worker metrics locally using Django test-instance settings')
    options = parser.parse_args()
    token = os.environ['OCAP_CYBER_E2E_TOKEN']
    tokens = [token]
    if options.pairs:
        tokens.append(os.environ['OCAP_CYBER_E2E_SECOND_TOKEN'])
        if tokens[0] == tokens[1] or options.holdout:
            parser.error('--pairs requires distinct tokens and already includes H1 and H2')
    notice = '2026-12-04'
    if options.audit:
        import django
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
        django.setup()
        from apps.accounts.models import AuthToken
        from apps.accounts.services import _sha256
        from apps.cyber.conf import NOTICE_VERSION
        notice = NOTICE_VERSION
        users = [AuthToken.objects.get(key_hash=_sha256(t), principal='MEMBER', user__isnull=False).user_id
                 for t in tokens]
        if len(set(users)) != len(tokens):
            parser.error('Use different test members')
    # Fixed endpoint, no redirects and no token in arguments, reports or response logs.
    url = 'http://127.0.0.1:8090/ocap/api/v1/cyber/inquiries'
    def run(index, case, barrier=None):
        try:
            with requests.Session() as client:
                client.trust_env = False
                client.headers.update(Authorization='Bearer ' + tokens[index])
                if barrier:
                    barrier.wait(timeout=10)
                arrivals = {} if options.audit else None
                qid, row, _ = measure(client, url, case, notice, arrivals=arrivals)
            if options.audit:
                row.update(audit_metrics(qid, users[index], arrivals))
            return row
        finally:
            if options.audit and barrier:
                from django.db import connections
                connections.close_all()

    rows = []
    if options.pairs:
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        with ThreadPoolExecutor(max_workers=2) as pool:
            for n, pair in enumerate(paired_cases(options.reverse), 1):
                gate = Barrier(2)
                pending = [pool.submit(run, i, case, gate) for i, case in enumerate(pair)]
                for future in pending:
                    row = dict(future.result(), batch=f'pair{n}')
                    rows.append(row)
                    print(json.dumps(row, ensure_ascii=False), flush=True)
    else:
        cases = CASES + (HOLDOUT if options.holdout else [])
        for case in (reversed(cases) if options.reverse else cases):
            row = run(0, case)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    print(json.dumps(summary(rows), ensure_ascii=False))
    if any('done' not in row or row.get('audit_missing') for row in rows):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
