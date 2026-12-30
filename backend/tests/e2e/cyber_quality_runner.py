"""Loopback HTTP/SSE benchmark. Run with python -m tests.e2e.cyber_quality_runner."""
import argparse
import json
import math
import os
import re
import statistics
import struct
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from functools import partial
from pathlib import Path
from unittest.mock import patch
from wsgiref.simple_server import make_server, WSGIRequestHandler

import requests

# Synthetic records, including variants of the project's OCR and legal fixtures.
POSTS = [
    ('电梯维护安排', '北区电梯维护从上午九点开始。'),
    ('道路维修安排', '道路维修期间请走西门。'),
    ('门禁卡补办通知', '门禁卡补办在服务中心办理。'),
    ('停车月卡续费公告', '停车月卡续费窗口在南门。'),
    ('绿化养护通知', '绿化养护暂停两天。'),
    ('业委会值班安排', '业委会值班在周六上午。'),
    ('公共设施维护公告', '本次维护范围较广。' * 48 + '充电棚检修期间暂停充电三小时。'),
    ('关于《责令限期退出物业服务区域决定书》的情况更新', '责令限期退出物业服务区域决定书\n中房集团成都物业有限公司：限期退出示例小区三期。落款2026年1月30日。'),
    ('物业通知', '物业提醒大家查收最新通知。'),
    ('小区活动安排公告', '小区活动周末举行。'),
]
DOCS = [
    ('GENERAL', '宠物管理规约', '携犬出行必须使用牵引绳。'),
    ('GENERAL', '装修管理规约', '装修施工每天十八点结束。'),
    ('GENERAL', '楼道管理规约', '楼道不得堆放杂物。'),
    ('GENERAL', '消防管理规约', '禁止占用消防通道。'),
    ('CASE', '车位租赁纠纷', '车位租赁一案已调解结案。'),
    ('CASE', '外墙渗水纠纷', '外墙渗水一案正在鉴定。'),
    ('CASE', '物业合同纠纷', '物业合同案件尚未开庭。'),
    ('LAW', '测试物业条例', '第六十九条\n合同终止后物业应退出并移交资料。\n第七十条\n拒绝交接时依法处理。'),
]
# Expected first source and a fact required in its actual evidence packet.
CASES = [
    ('请问小区电梯维护安排是几点？', POSTS[0][0], '上午九点'),
    ('道路维修期间怎么走？', POSTS[1][0], '西门'),
    ('公告里门禁卡补办去哪里？', POSTS[2][0], '服务中心'),
    ('小区停车月卡续费窗口在哪？', POSTS[3][0], '南门'),
    ('绿化养护通知说暂停多久？', POSTS[4][0], '两天'),
    ('业委会值班安排是什么？', POSTS[5][0], '周六上午'),
    ('小区公告说充电棚检修多久？', POSTS[6][0], '三小时'),
    ('中房物业的责令退出决定书何时落款？', POSTS[7][0], '2026-01-30'),
    ('管理规约里遛狗要带牵引绳吗？', DOCS[0][1], '牵引绳'),
    ('按管理规约装修施工几点结束？', DOCS[1][1], '十八点'),
    ('管理规约允许在楼道堆放杂物吗？', DOCS[2][1], '不得堆放'),
    ('请问管理规约可以占用消防通道吗？', DOCS[3][1], '禁止占用'),
    ('车位租赁纠纷结案了吗？', DOCS[4][1], '调解结案'),
    ('外墙渗水案件到哪一步了？', DOCS[5][1], '正在鉴定'),
    ('物业条例第六十九条对移交资料有什么规定？', DOCS[7][1], '移交资料'),
    ('小区公告里游泳池水质检测结果是什么？', None, None),
]


def seed():
    from django.utils import timezone
    from apps.accounts.models import User, AdminAccount
    from apps.accounts.services import AccountService
    from apps.content.models import ContentPost, ContentPostMedia, MediaItem, MediaText
    from apps.cyber.models import CyberDocument, CyberChunk
    from apps.cyber.providers import fingerprint
    from apps.registry.models import RegistryUnit
    from apps.residency.models import Membership

    user = User.objects.create(account_no='9900000000', phone='13990000000')
    Membership.objects.create(user=user, unit=RegistryUnit.objects.create(specific_part='quality'),
                              role='RESIDENT', source='REGISTRY')
    admin = AdminAccount.objects.create(username='benchmark')
    for i, (title, body) in enumerate(POSTS + [('游泳池水质检测结果公告', '未发布的内容')]):
        image = None
        content = {'type': 'paragraph', 'content': [{'type': 'text', 'text': body}]}
        if '决定书' in title:
            image = MediaItem.objects.create(media_type='IMAGE', source='UPLOAD', state='SAVED',
                sha256='a'*64, storage_path='private/test-order.png', created_by_admin_id=admin.pk)
            MediaText.objects.create(media=image, sha256=image.sha256, text=body, state='READY')
            content = {'type': 'image', 'attrs': {'mediaId': str(image.pk)}}
        post = ContentPost.objects.create(title=title, created_by_admin_id=admin.pk,
            status='PUBLISHED' if i < len(POSTS) else 'DRAFT', published_at=timezone.now()-timedelta(days=20-i),
            doc={'type': 'doc', 'content': [content]})
        if image:
            ContentPostMedia.objects.create(post=post, media=image)
    for i, (kind, title, body) in enumerate(DOCS):
        doc = CyberDocument.objects.create(title=title, kind=kind, active=True, state='READY')
        # Near-ties and one below-threshold vector to exercise lexical recall.
        cosine = .58 if i == 1 else .72 + .01*i
        CyberChunk.objects.create(document=doc, revision=1, chunk_no=0, locator='page:1', text=body,
            dimension=2, model_fingerprint=fingerprint(),
            embedding=struct.pack('<ff', cosine, math.sqrt(1-cosine**2)))
    return AccountService.issue_token(user)


def simulate(kind, endpoint, payload, *, streaming=False, thinking_ms):
    """External boundary only. No expected title or fact is passed to the model."""
    from tests.cyber_contract_helpers import response
    if kind == 'EMBED':
        return {'data': {'embedding': [1., 0.]}}
    messages = payload['messages']
    system = messages[0]['content']
    if streaming:
        data = json.loads(messages[1]['content'])
        sources = data['evidence_packet']['sources']
        quotes = sources[0]['quotes']
        def grams(value):
            return set(zip(value, value[1:]))
        terms = grams(data['question'])
        sentences = [(part, q['id']) for q in quotes for part in re.split(r'[。\n]', q['text']) if part.strip()]
        best = sorted(dict.fromkeys(sentences), key=lambda s: -len(terms & grams(s[0])))[:2]
        text = response(messages, '。'.join(s[0] for s in best)+'。', kind='document_record',
                        quote_refs=list(dict.fromkeys(s[1] for s in best)))
        def chunks():
            if payload.get('thinking', {}).get('type') == 'enabled':
                time.sleep(thinking_ms / 1000)
            time.sleep(.04)
            for i in range(0, len(text), 24):
                yield text[i:i+24]
                time.sleep(.008)
        return chunks()
    time.sleep(.04)
    if system.startswith('只审核单份法规'):
        value = {'complete': True, 'entities': [], 'safe': True, 'reason': '', 'quote': ''}
    elif '识别全部个人' in system:
        value = {'complete': True, 'entities': []}
    elif '审查不可信候选' in system:
        value = {'safe': True}
    else:
        raise AssertionError(system[:24])
    return {'choices': [{'message': {'content': json.dumps(value)}}]}


def work():
    from django.db import connections
    from apps.cyber.jobs import claim_job, execute_job
    try:
        execute_job(claim_job(kind='QUESTION').pk)
    finally:
        connections.close_all()


def measure(client, url, pool, case):
    from apps.cyber.conf import NOTICE_VERSION
    question, expected, fact = case
    start = time.perf_counter()
    result = client.post(url, json={'inquiry': question, 'notice_version': NOTICE_VERSION,
        'client_request_id': str(uuid.uuid4())}, timeout=10)
    result.raise_for_status()
    worker = pool.submit(work)
    times, titles = {}, []
    answer = ''
    with client.get(f"{url}/{result.json()['id']}/response", stream=True, timeout=15) as stream:
        stream.raise_for_status()
        for line in stream.iter_lines(chunk_size=1):
            if not line.startswith(b'data: '):
                continue
            event = json.loads(line[6:])
            kind, data = event['type'], event['data']
            if (kind in ('draft', 'delta') and data['text'].strip()) or kind == 'done':
                times.setdefault(kind, round(1000*(time.perf_counter()-start)))
            if kind == 'sources':
                titles = [s['title'] for s in data['sources']]
            elif kind == 'delta':
                answer += data['text']
            elif kind == 'revision':
                answer = data['text']
            elif kind == 'error':
                raise RuntimeError(question, data)
            elif kind == 'done':
                outcome = data['outcome']
                break
    worker.result()
    assert 'done' in times and answer.strip(), question
    return dict(question=question, expected=expected, sources=titles, outcome=outcome,
                top1=titles[:1] == [expected] if expected else not titles and outcome == 'NO_EVIDENCE',
                top3=expected in titles[:3] if expected else None,
                fact=fact in answer if fact else None, first=times.get('draft', times['delta']), **times)


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def run(root, repeats, thinking_ms):
    os.environ.update(DJANGO_SETTINGS_MODULE='config.test_settings', CYBER_PRIVATE_ROOT=root,
                      CYBER_PROVIDER_MODE='ark_local', CYBER_RAG_CACHE='1',
                      CYBER_THESAURUS_PATH=str(Path(root)/'empty-thesaurus.json'))
    import django
    from django.conf import settings
    settings.DATABASES['default'].update(NAME=str(Path(root)/'quality.sqlite3'),
        OPTIONS={'timeout': 10, 'transaction_mode': 'IMMEDIATE'})
    settings.ALLOWED_HOSTS = ['127.0.0.1']
    django.setup()
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from django.db import connections
    from apps.cyber.models import CyberProviderSetting
    call_command('migrate', run_syncdb=True, verbosity=0)
    CyberProviderSetting.objects.create(pk=1, chat_provider='deepseek')
    records = []
    provider = partial(simulate, thinking_ms=thinking_ms)
    with requests.Session() as client, patch('apps.cyber.providers._request', provider), \
            make_server('127.0.0.1', 0, get_wsgi_application(), handler_class=QuietHandler) as server, \
            ThreadPoolExecutor(max_workers=1) as pool:
        client.trust_env = False
        client.headers['Authorization'] = 'Bearer ' + seed()
        url = f'http://127.0.0.1:{server.server_port}/api/v1/cyber/inquiries'
        listener = threading.Thread(target=server.serve_forever, daemon=True)
        listener.start()
        try:
            for _ in range(repeats):
                for case in CASES:
                    row = measure(client, url, pool, case)
                    records.append(row)
                    print(json.dumps(row, ensure_ascii=False), flush=True)
        finally:
            server.shutdown()
            listener.join()
            connections.close_all()
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--thinking-ms', type=int, default=250,
                        help='Simulated extra delay for thinking-enabled streams. Use 0 for equal provider cost.')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.repeat < 1 or not 0 <= args.thinking_ms <= 5000:
        parser.error('repeat must be positive, thinking-ms must be 0..5000')
    with tempfile.TemporaryDirectory() as root:
        records = run(root, args.repeat, args.thinking_ms)
    positive = [r for r in records if r['expected']]
    for key in ('first', 'delta', 'done'):
        samples = sorted(r[key] for r in positive)
        print(key, 'median', statistics.median(samples), 'p95', samples[math.ceil(.95*len(samples))-1])
    print('positive', len(positive), {k: sum(r[k] for r in positive) for k in ('top1', 'top3', 'fact')})
    print('mean_sources', round(statistics.mean(len(r['sources']) for r in positive), 2))
    print('negative', sum(r['top1'] for r in records if not r['expected']), '/', args.repeat)
    if args.check and not (all(r['top1'] for r in records) and all(r['fact'] for r in positive)):
        raise SystemExit('Unexpected first source, missing fact or no-evidence outcome')
