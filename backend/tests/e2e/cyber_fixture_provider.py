"""Only external provider boundaries are replaced; no orchestration patches."""
import json, os, time
from pathlib import Path
import tempfile
ROOT = Path(os.environ.get('CYBER_FIXTURE_ROOT', str(Path(tempfile.gettempdir()) / 'ocap-cyber-browser')))
def control():
    try: return json.loads((ROOT / 'control.json').read_text(encoding='utf-8-sig'))
    except FileNotFoundError: return {}
def record(kind, **data):
    ROOT.mkdir(exist_ok=True)
    with (ROOT / 'events.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps({'time':time.time(), 'pid':os.getpid(), 'kind':kind, **data},ensure_ascii=False)+'\n')
def reply(messages):
    system=messages[0]['content']; c=control()
    record('provider', system=system[:24])
    if system.startswith('只输出JSON'):
        q=json.loads(messages[1]['content'])['question']
        domains=[('case','CASE')] if '案件' in q else [('knowledge','GENERAL')]
        if '公开' in q: domains=[('recent','public_info')]
        if '法律' in q: domains.append(('legal','LAW'))
        return json.dumps({'actions':[{'action':a,'domain':d,'query':'' if a=='recent' else '历史案件' if d=='CASE' else '法律规定' if d=='LAW' else q,'confidence':1,'entities':[],'time':None,'clarify':None} for a,d in domains]})
    if '识别全部个人' in system: return json.dumps({'complete':not c.get('privacy_reject'), 'entities':[]})
    if '审查不可信候选' in system: return '{"safe":true}'
    if '独立分析疑似' in system:
        record('risk_started'); time.sleep(c.get('risk_delay',0)); record('risk_finished')
        if c.get('risk_fail'): raise ValueError('OFFLINE_RISK_FAILURE')
        return '{"state":"NO_SIGNAL","type":"","evidence":"","reason":"正常问题"}'
    if system.startswith('你是legal') and c.get('partial_fail'):
        from apps.cyber.providers import ProviderError
        raise ProviderError('OFFLINE_FAILURE')
    data=json.loads(messages[1]['content'])
    return '依据材料：'+ '\n'.join(q['text'] for src in data.get('evidence_packet',{}).get('sources',[]) for q in src['quotes'])
def chat(messages):
    from apps.cyber.contracts import current_budget
    budget=current_budget.get()
    if budget: budget.consume('llm')
    return reply(messages)
def chat_stream(messages, *, budget):
    from apps.cyber.runtime import current_execution
    from apps.cyber.graph import compiled_graph
    execution = current_execution.get()
    budget.consume('llm'); record('stream_started', question_id=getattr(execution, 'question_id', None), graph_id=id(compiled_graph()))
    time.sleep(control().get('delay',0))
    text=reply(messages)
    if 'evidence_packet' in messages[1]['content']:
        # 专家必须走真实契约，否则整条链路会以 EXPERT_CONTRACT_INVALID 失败。
        from tests.cyber_contract_helpers import response
        text=response(messages,text)
    for i in range(0,len(text),20):
        budget.check(); yield text[i:i+20]
    record('stream_finished')
def install():
    from apps.cyber import providers
    providers.chat=chat; providers.chat_stream=chat_stream
    providers.embed=embed
    providers.fingerprint=lambda:'browser-fixture'
    providers._request=lambda *a,**kw: (_ for _ in ()).throw(AssertionError('Network prohibited'))
    from apps.integrations.fakes import FakeSmsGateway
    original=FakeSmsGateway.send_code
    def send(self, phone, code, purpose):
        original(self,phone,code,purpose); record('sms',phone=phone,code=code,purpose=purpose)
    FakeSmsGateway.send_code=send

import threading
_embed_lock=threading.Lock()
_embed_active=0
def embed(texts):
    global _embed_active
    with _embed_lock:
        _embed_active+=1
        record('embed',count=len(texts),active=_embed_active)
    try:
        time.sleep(control().get('embed_delay',0))
        return [[1.,0.] for _ in texts]
    finally:
        with _embed_lock: _embed_active-=1
