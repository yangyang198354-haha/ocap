"""MOD-457: fenced, bounded metadata; no prompts, material or generated answers."""
import json
from django.db import transaction
from .models import CyberQuestion, CyberJob
from .permissions import require_eligible


KEYS={'schema_version','engine','graph_version','profile_version','plan_digest','owner_attempt','state','published','tasks'}
TASK_KEYS={'id','action','domain','expert','skill','skill_version','depends_on','on_failure','completion','status','attempt','elapsed_ms','hit_count','error_code','time','initiator','recipient'}


def diagnostic_projection(metadata):
    if not isinstance(metadata,dict) or not metadata: return {}
    if set(metadata)-KEYS or len(json.dumps(metadata))>32768 or not isinstance(metadata.get('tasks'),list) or len(metadata['tasks'])>4:
        raise ValueError('PLAN_INVALID')
    if any(not isinstance(t,dict) or set(t)-TASK_KEYS for t in metadata['tasks']): raise ValueError('PLAN_INVALID')
    from datetime import date
    from .experts import EXPERTS
    from .skill_registry import load_skills
    if metadata.get('schema_version')!=1 or metadata.get('engine')!='langgraph' or metadata.get('state') not in ('RUNNING','COMPLETE','FAILED','CANCELLED') or type(metadata.get('published')) is not bool:
        raise ValueError('PLAN_INVALID')
    import re
    if not re.fullmatch('[0-9a-f]{64}',metadata.get('plan_digest','')) or any(not isinstance(metadata.get(k),str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',metadata[k]) for k in ('graph_version','profile_version')):
        raise ValueError('PLAN_INVALID')
    if metadata.get('owner_attempt') is not None and (type(metadata['owner_attempt']) is not int or not 0<=metadata['owner_attempt']<=2): raise ValueError('PLAN_INVALID')
    skills=load_skills(); ids=[]
    for t in metadata['tasks']:
        if t.get('completion', 'ANSWER_OR_EXPLICIT_GAP') not in ('ANSWER_OR_EXPLICIT_GAP', 'EVIDENCE_ONLY'): raise ValueError('PLAN_INVALID')
        if t.get('id') not in ('t1','t2','t3','t4') or t['id'] in ids or t.get('expert') not in EXPERTS or t.get('skill') not in skills: raise ValueError('PLAN_INVALID')
        ids.append(t['id']); spec=skills[t['skill']]
        if t.get('skill_version')!=spec['version'] or t['expert'] not in spec['allowed_experts'] or t.get('domain') not in spec['domains'] or t.get('initiator')!='coordinator' or t.get('recipient')!=t['expert']: raise ValueError('PLAN_INVALID')
        if t.get('status') not in ('PLANNED','RUNNING','COMPLETE','NO_EVIDENCE','FAILED','SKIPPED','CANCELLED') or t.get('on_failure') not in ('continue','skip_dependents'): raise ValueError('PLAN_INVALID')
        from .routing import ACTIONS
        if t.get('action') not in ACTIONS or not isinstance(t.get('depends_on'),list) or any(d not in ('t1','t2','t3','t4') for d in t['depends_on']): raise ValueError('PLAN_INVALID')
        if t.get('attempt')!=metadata.get('owner_attempt'): raise ValueError('PLAN_INVALID')
        for key in ('elapsed_ms','hit_count'):
            if key in t and (type(t[key]) is not int or not 0<=t[key]<=1000000): raise ValueError('PLAN_INVALID')
        from .observability import safe_code
        if t.get('error_code') is not None and (not isinstance(t['error_code'],str) or safe_code(t['error_code']) != t['error_code']): raise ValueError('PLAN_INVALID')
        if t.get('time') is not None:
            period=t['time']
            if not isinstance(period,dict) or set(period)!={'start','end'}: raise ValueError('PLAN_INVALID')
            for value in period.values():
                if value is not None and (not isinstance(value,str) or len(value)!=10 or date.fromisoformat(value).isoformat()!=value): raise ValueError('PLAN_INVALID')
    if any(d not in ids for t in metadata['tasks'] for d in t['depends_on']): raise ValueError('PLAN_INVALID')
    return json.loads(json.dumps(metadata))


def save_orchestration(question_id, metadata, *, attempt=None):
    data=diagnostic_projection(metadata)
    with transaction.atomic():
        row=CyberQuestion.objects.select_for_update().select_related('user').get(pk=question_id,state='RUNNING')
        require_eligible(row.user)
        from django.utils import timezone
        if row.deadline_at and row.deadline_at<=timezone.now(): raise ValueError('DEADLINE_EXCEEDED')
        if attempt is not None and not CyberJob.objects.filter(kind='QUESTION',object_id=str(row.pk),state='RUNNING',attempts=attempt,lease_until__gt=timezone.now()).exists():
            raise ValueError('CANCELLED')
        if row.orchestration and row.orchestration.get('plan_digest') != data['plan_digest']: raise ValueError('PLAN_INVALID')
        row.orchestration=data; row.save(update_fields=['orchestration'])
