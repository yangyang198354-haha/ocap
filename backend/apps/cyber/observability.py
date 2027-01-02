"""MOD-459: closed process facts and diagnostics, never model text."""
import json
from contextvars import ContextVar
from contextlib import nullcontext
from django.db import transaction
from django.utils import timezone
from .finance_intent import FINANCE_DOMAINS
from .models import CyberQuestion, CyberJob, CyberEvent, CyberTrace

scope = ContextVar('cyber_observation', default=None)
STAGES = {'route','plan','retrieve','expert','fuse','review'}
STATUSES = {'PENDING','WAITING','RUNNING','COMPLETE','SKIPPED','FAILED','CANCELLED','NO_EVIDENCE'}
KINDS = {'request','stage','plan','task','tool','terminal'}
EXPERTS = {'coordinator','public','finance','community','case','legal','risk'}
SKILLS = {'selfintro','clarify','rewrite','public_info','public_passage','resolutions',*FINANCE_DOMAINS,'community_knowledge','case_knowledge','legal_knowledge','risk_analysis'}
CODES = {'DATE_EVIDENCE_CONFLICT','ROUTE_FORMAT_INVALID','ROUTE_CONTRACT_INVALID','ROUTE_LOW_CONFIDENCE','ROUTE_AMBIGUOUS','ROUTE_UNRESOLVED','NO_EVIDENCE','TASK_FAILED','INTERNAL_ERROR','DEPENDENCY_FAILED','OBSERVABILITY_SCHEMA_INVALID','OBSERVABILITY_WRITE_FAILED','CYBER_DISABLED'}
def safe_code(code):
    if not isinstance(code,str):return 'INTERNAL_ERROR'
    from .providers import PROVIDER_CODES
    from .privacy import PRIVACY_CODES
    return code if code in CODES | PROVIDER_CODES | PRIVACY_CODES | {'OK','CANCELLED','DEADLINE_EXCEEDED','BUDGET_EXHAUSTED','SOURCE_REVOKED','EXECUTION_INTERRUPTED','TASK_TIMEOUT','PROFILE_INVALID','PLAN_INVALID','DELEGATION_DENIED','SKILL_INVALID','SKILL_NOT_ALLOWED','LEASE_EXHAUSTED'} else 'INTERNAL_ERROR'

def _validate(event):
    allowed={'kind','stage','task_id','status','expert','skill','depends_on','elapsed_ms','hit_count','code'}
    if not isinstance(event,dict) or set(event)-allowed or not isinstance(event.get('kind'),str) or event['kind'] not in KINDS or not isinstance(event.get('status'),str) or event['status'] not in STATUSES:
        raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
    for key,values in [('stage',STAGES),('task_id',{f't{i}' for i in range(1,9)}),('expert',EXPERTS),('skill',SKILLS)]:
        if event.get(key) is not None and (not isinstance(event[key],str) or event[key] not in values): raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
    for key in ('elapsed_ms','hit_count'):
        if key in event and (type(event[key]) is not int or not 0<=event[key]<=1000000): raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
    if 'depends_on' in event and (not isinstance(event['depends_on'],list) or len(event['depends_on'])>7 or any(not isinstance(d,str) or d not in {f't{i}' for i in range(1,9)} for d in event['depends_on'])): raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
    if event.get('code') is not None and (not isinstance(event['code'],str) or not event['code'] or safe_code(event['code'])!=event['code']): raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
    return dict(event)

def diagnostic_details(value):
    if not value:return {}
    if isinstance(value, dict) and value.get('version') == 2:
        from .performance import validate_snapshot
        return value if validate_snapshot(value) else {}
    allowed={'version','attempt','kind','stage','task_id','status','expert','skill','depends_on','elapsed_ms','hit_count','code','field_path','output_shape','entity_count','exception_class','location','contract_rule','output_length','output_sha256'}
    if not isinstance(value,dict) or set(value)-allowed or type(value.get('version')) is not int or value['version']!=1 or type(value.get('attempt')) is not int or not 1<=value['attempt']<=100:return {}
    try:_validate({k:v for k,v in value.items() if k in {'kind','stage','task_id','status','expert','skill','depends_on','elapsed_ms','hit_count','code'}})
    except (ValueError,TypeError):return {}
    checks={'field_path':{'actions','actions[].confidence','actions[].entities','actions[].time','actions[].action'},'output_shape':{'object','array','string','invalid_json','other'},'exception_class':{'ValueError','TypeError','ProviderError','PrivacyError','Exception'},'location':STAGES}
    if any(k in value and (not isinstance(value[k],str) or value[k] not in values) for k,values in checks.items()):return {}
    if 'entity_count' in value and (type(value['entity_count']) is not int or not 0<=value['entity_count']<=500):return {}
    if 'contract_rule' in value and (not isinstance(value['contract_rule'],str) or not 0<len(value['contract_rule'])<=120):return {}
    if 'output_length' in value and (type(value['output_length']) is not int or not 0<=value['output_length']<=100000):return {}
    if 'output_sha256' in value and (not isinstance(value['output_sha256'],str) or len(value['output_sha256'])!=16 or any(c not in '0123456789abcdef' for c in value['output_sha256'])):return {}
    return dict(value)

def emit_process(question_id, *, attempt, event, supervisor=False, detail=None):
    from django.db import DatabaseError
    try:
        from .audit_buffer import current_buffer
        buffer=current_buffer()
        if buffer and buffer.question_id==question_id and attempt==buffer.attempt and not supervisor:
            if event.get('kind')=='terminal':
                buffer.flush(checkpoint=True)
            else:
                buffer.process(event,detail)
                # The admission receipt is already durable. Route progress shares
                # the plan write or the pre-dispatch checkpoint of the classifier.
                return None
        # Direct calls have no lease, so their event must be written synchronously.
        # The diagnostic sink re-enters the buffer lock inside the DB transaction.
        # Take it first, in the same order as budget debits and terminal publication.
        with buffer.lock if buffer and buffer.question_id == question_id else nullcontext():
            return _emit_process(question_id,attempt=attempt,event=event,supervisor=supervisor,detail=detail)
    except DatabaseError:
        import sys
        print('OBSERVABILITY_WRITE_FAILED',file=sys.stderr)
        raise ValueError('OBSERVABILITY_WRITE_FAILED') from None


def _emit_process_batch_locked(q, entries, *, attempt):
    """One fresh fence and one sequence allocation for a whole process batch."""
    if not entries: return
    from .live_stream import archive_locked, notify
    archive_locked(q)
    from django.db.models import Count,Max,Q
    from .permissions import eligible
    owner=q.state in ('RUNNING','QUEUED') and eligible(q.user) and CyberJob.objects.filter(
        kind='QUESTION',object_id=str(q.pk),state='RUNNING',attempts=attempt,lease_until__gt=timezone.now()).exists()
    aggregate=q.events.aggregate(count=Count('pk',filter=Q(type='process')),seq=Max('seq'))
    count,seq=aggregate['count'],aggregate['seq'] or 0
    latest={}
    for payload in q.events.filter(type='process',payload__kind__in=['plan','task','terminal']).order_by('seq').values_list('payload',flat=True):
        if payload.get('attempt')!=attempt: continue
        if payload.get('kind')=='terminal': owner=False
        if payload.get('task_id'): latest[payload['task_id']]=payload
    for task in q.orchestration.get('tasks',[]):
        latest.setdefault(task['id'],{'status':task.get('status')})
    events=[]
    for entry in entries:
        event=_validate(entry['event'])
        if event['kind']=='terminal': raise ValueError('AUDIT_BATCH_INVALID')
        _diagnostic_parts(entry['detail'])
        reserve=sum(task.get('status') in ('PLANNED','PENDING','WAITING','RUNNING') for task in latest.values())
        if not owner or count>=127-reserve: continue
        seq+=1; count+=1
        events.append(CyberEvent(question=q,seq=seq,type='process',payload={'version':1,'request_id':str(q.pk),
            'attempt':attempt,'occurred_at':entry['occurred_at'],'truncated':count>=127,**event}))
        if event.get('task_id'): latest[event['task_id']]=event
    CyberEvent.objects.bulk_create(events)
    if events:
        notify(events[-1])

def _emit_process(question_id, *, attempt, event, supervisor=False, detail=None):
    event=_validate(event)
    with transaction.atomic():
        q=CyberQuestion.objects.select_for_update().select_related('user').filter(pk=question_id).first()
        if not q or q.state not in ('RUNNING','QUEUED'): return None
        from .live_stream import archive_locked, notify
        archive_locked(q)
        from .permissions import eligible
        if not eligible(q.user):return None
        if attempt is not None and not CyberJob.objects.filter(kind='QUESTION',object_id=str(q.pk),state='RUNNING',attempts=attempt,lease_until__gt=timezone.now()).exists(): return None
        count=q.events.filter(type='process').count()
        latest={}
        # 只加载任务状态相关事件，避免每次写入都解析全部过程帧。
        for payload in q.events.filter(type='process',payload__kind__in=['plan','task','terminal']).order_by('seq').values_list('payload',flat=True):
            if payload.get('attempt') != (attempt or 1):continue
            if payload.get('kind')=='terminal':return None
            if payload.get('task_id') and payload.get('kind') in ('plan','task'):
                latest[payload['task_id']]=payload
        for task in q.orchestration.get('tasks',[]):
            if task.get('id') not in latest:
                latest[task['id']]={'task_id':task['id'],'expert':task['expert'],'skill':task['skill'],'status':task.get('status')}
        unfinished={'PLANNED','PENDING','WAITING','RUNNING'}
        reserve=sum(task.get('status') in unfinished for task in latest.values())
        # Reserve one terminal and one closure for each unfinished fixed-plan task.
        if count>=127-reserve and event['kind']!='terminal': return None
        if count>=128:return None
        if event['kind']=='terminal':
            for task_id,task in latest.items():
                if task.get('status') not in ('PLANNED','PENDING','WAITING','RUNNING'):continue
                status='CANCELLED' if event['status']=='CANCELLED' else 'FAILED' if task['status']=='RUNNING' else 'SKIPPED'
                closure={k:task[k] for k in ('task_id','expert','skill','depends_on') if k in task}
                closure.update(kind='task',stage=event.get('stage'),status=status,code=event.get('code'))
                if count<127:
                    seq=(q.events.order_by('-seq').values_list('seq',flat=True).first() or 0)+1
                    CyberEvent.objects.create(question=q,seq=seq,type='process',payload={'version':1,'request_id':str(q.pk),'attempt':attempt or 1,'occurred_at':timezone.now().isoformat(),**closure})
                    _record_detail_locked(q,attempt=attempt,detail=closure,supervisor=supervisor)
                    count+=1
                for meta in q.orchestration.get('tasks',[]):
                    if meta.get('id')==task_id and meta.get('status') in unfinished:meta['status']=status
            if q.orchestration:q.save(update_fields=['orchestration'])
        seq=(q.events.order_by('-seq').values_list('seq',flat=True).first() or 0)+1
        payload={'version':1,'request_id':str(q.pk),'attempt':attempt or 1,'occurred_at':timezone.now().isoformat(),'truncated':count>=127,**event}
        notify(CyberEvent.objects.create(question=q,seq=seq,type='process',payload=payload))
        _record_detail_locked(q,attempt=attempt,detail=detail or event,supervisor=supervisor)
        return seq

def _diagnostic_parts(detail):
    if not isinstance(detail,dict) or set(detail)-{'kind','stage','task_id','status','expert','skill','depends_on','elapsed_ms','hit_count','code','field_path','output_shape','entity_count','exception_class','location'}:raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
    base={k:v for k,v in detail.items() if k in {'kind','stage','task_id','status','expert','skill','depends_on','elapsed_ms','hit_count','code'}}
    _validate(base)
    extras={}
    for k,values in [('field_path',{'actions','actions[].confidence','actions[].entities','actions[].time','actions[].action'}),('output_shape',{'object','array','string','invalid_json','other'}),('exception_class',{'ValueError','TypeError','ProviderError','PrivacyError','Exception'}),('location',STAGES)]:
        if detail.get(k) is not None:
            if not isinstance(detail[k],str) or detail[k] not in values:raise ValueError('OBSERVABILITY_SCHEMA_INVALID')
            extras[k]=detail[k]
    if type(detail.get('entity_count')) is int:extras['entity_count']=min(500,max(0,detail['entity_count']))
    return base,extras


def _record_detail_locked(q, *, attempt, detail, supervisor=False):
    """在已锁定的问题事务内写诊断，避免重复加锁与租约查询。"""
    base,extras=_diagnostic_parts(detail)
    from .contracts import current_budget
    budget = current_budget.get()
    sink = getattr(budget, 'diagnostic_sink', None)
    if sink and getattr(budget, 'question_id', None) == q.pk:
        # Public process events remain durable immediately; duplicate admin facts are batched.
        return sink(base, extras, attempt)
    count=q.traces.exclude(details={}).count()
    if count>=256 or (count>=255 and base['kind']!='terminal'):return None
    d={'version':1,'attempt':attempt or 1,**base,**extras}
    return CyberTrace.objects.create(question=q,stage=base.get('stage') or 'route',expert=base.get('expert'),tool=base['kind'],error_code=base.get('code'),elapsed_ms=base.get('elapsed_ms',0),hit_count=base.get('hit_count',0),details=d).pk


def record_diagnostic(question_id, *, attempt, detail, supervisor=False):
    base,extras=_diagnostic_parts(detail)
    from .contracts import current_budget
    budget=current_budget.get()
    sink=getattr(budget,'diagnostic_sink',None)
    if (sink and not supervisor and getattr(budget,'question_id',None)==question_id
            and getattr(getattr(budget,'audit',None),'attempt',None)==(attempt or 1)):
        # Closed diagnostic facts have no data access or public side effects. Buffer
        # locally; the durable batch is locked at flush. Tool/public writes still
        # perform their own fresh account, lease and question checks.
        return sink(base,extras,attempt)
    with transaction.atomic():
        q=CyberQuestion.objects.select_for_update().select_related('user').filter(pk=question_id).first()
        if not q or q.state not in ('QUEUED','RUNNING'):return None
        from .permissions import eligible
        if not eligible(q.user):return None
        if attempt is not None and not CyberJob.objects.filter(kind='QUESTION',object_id=str(q.pk),state='RUNNING',attempts=attempt,lease_until__gt=timezone.now()).exists():return None
        return _record_detail_locked(q,attempt=attempt,detail=detail,supervisor=supervisor)

def observe(kind,status,**fields):
    current=scope.get()
    if current:
        q,attempt,stage,task=current
        detail={'kind':kind,'status':status,'stage':stage,'task_id':task,**fields}
        if kind == 'tool':
            return emit_process(q,attempt=attempt,event={k:v for k,v in detail.items() if k in {'kind','stage','task_id','status','code','elapsed_ms','hit_count'}},detail=detail)
        return record_diagnostic(q,attempt=attempt,detail=detail)

def public_process(question):
    if question.expires_at<=timezone.now():return {'version':1,'available':False,'last_seq':0,'state':'EXPIRED','outcome':None,'events':[]}
    events=[{'seq':e.seq,'type':'process','data':_validate({k:v for k,v in e.payload.items() if k in {'kind','stage','task_id','status','expert','skill','depends_on','elapsed_ms','hit_count','code'}}) | {k:e.payload[k] for k in ('version','request_id','attempt','occurred_at') if k in e.payload}} for e in question.events.filter(type='process').order_by('seq')[:128]]
    return {'version':1,'available':bool(events),'truncated':len(events)>=127,'last_seq':question.events.order_by('-seq').values_list('seq',flat=True).first() or 0,'state':question.state,'outcome':question.outcome,'events':events}

def admin_diagnostics(question):
    return list(question.traces.exclude(details={}).values('id','stage','details')[:256])
