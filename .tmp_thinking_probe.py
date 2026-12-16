"""实测 SSE 各事件的到达时序，重点看 thinking（推理）首字节时间。"""
import json
import os
import time
import uuid

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import requests

from apps.accounts.models import User
from apps.accounts.services import AccountService
from apps.cyber.permissions import eligible

BASE = 'http://127.0.0.1:9000/api/v1'
QUESTION = '业主大会表决需要多少业主同意？'


def pick_user():
    for user in User.objects.order_by('pk')[:300]:
        try:
            if eligible(user):
                return user
        except Exception:
            continue
    return None


user = pick_user()
headers = {'Authorization': 'Bearer ' + AccountService.issue_token(user)}
started = time.monotonic()
created = requests.post(BASE + '/cyber/questions',
                        json={'question': QUESTION, 'client_request_id': str(uuid.uuid4())},
                        headers=headers, timeout=30)
qid = created.json()['id']
print('POST_OK %.2fs id=%s' % (time.monotonic() - started, qid), flush=True)

counts = {}
with requests.get(BASE + '/cyber/questions/' + qid + '/stream?after=0',
                  headers=headers, stream=True, timeout=400) as response:
    for raw in response.iter_lines(decode_unicode=False):
        now = time.monotonic() - started
        if not raw:
            continue
        if raw.startswith(b':'):
            continue
        if not raw.startswith(b'data: '):
            continue
        try:
            event = json.loads(raw[6:].decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            continue
        kind = event.get('type')
        data = event.get('data') or {}
        counts[kind] = counts.get(kind, 0) + 1
        text = data.get('text') or ''
        if kind == 'thinking' or counts[kind] == 1 or kind in ('done', 'error'):
            print('T+%6.2fs %-9s #%d %s' % (now, kind, counts[kind], text[:70].replace('\n', ' ')), flush=True)
        if kind in ('done', 'error'):
            break
print('COUNTS', counts, flush=True)
print('TOTAL %.1fs' % (time.monotonic() - started), flush=True)
