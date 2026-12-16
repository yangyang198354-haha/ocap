"""MOD-457: fenced, bounded metadata; no prompts, material or generated answers."""
import json
from django.db import transaction
from .models import CyberQuestion, CyberJob
from .permissions import require_eligible


KEYS={'schema_version','engine','graph_version','profile_version','plan_digest','owner_attempt','state','published','tasks','react'}
TASK_KEYS={'id','action','domain','expert','skill','skill_version','depends_on','on_failure','completion','status','attempt','elapsed_ms','hit_count','error_code','time','initiator','recipient'}
TASK_KEYS|={'result_contract','reanalysis_of','superseded_by'}


def diagnostic_projection(metadata):
    if not isinstance(metadata,dict) or not metadata: return {}
    if set(metadata)-KEYS or len(json.dumps(metadata))>32768 or not isinstance(metadata.get('tasks'),list) or len(metadata['tasks'])>8:
        raise ValueError('PLAN_INVALID')
    if any(not isinstance(t,dict) or set(t)-TASK_KEYS for t in metadata['tasks']): raise ValueError('PLAN_INVALID')
    react=metadata.get('react')
    if react is not None:
        allowed={'state','round','gaps','stop_reason','revisions','observed_tasks'}
        if not isinstance(react,dict) or set(react)!=allowed or react['state'] not in ('OBSERVE','DECIDE','ACT','READY','WAITING_INPUT','COMPLETE') or type(react['round']) is not int or not 0<=react['round']<=2:
            raise ValueError('PLAN_INVALID')
        from .react import GAPS
        if not isinstance(react['gaps'],list) or len(react['gaps'])>6 or any(g not in GAPS for g in react['gaps']): raise ValueError('PLAN_INVALID')
        if react['stop_reason'] not in (None,'finish','ask_user','no_new_query','no_new_evidence','invalid_decision','input_limit','round_limit','budget_limit','task_limit','analysis_ready','reanalysis_limit','request_exhausted'): raise ValueError('PLAN_INVALID')
        import re
        if not isinstance(react['revisions'],list) or len(react['revisions'])>2: raise ValueError('PLAN_INVALID')
        for revision in react['revisions']:
            if not isinstance(revision,dict) or set(revision)!={'previous_digest','digest','added_tasks'} or any(not re.fullmatch('[0-9a-f]{64}',revision.get(k,'')) for k in ('previous_digest','digest')) or not isinstance(revision['added_tasks'],list) or len(revision['added_tasks'])>2 or any(t not in [f't{i}' for i in range(1,9)] for t in revision['added_tasks']): raise ValueError('PLAN_INVALID')
        if not isinstance(react['observed_tasks'],list) or len(react['observed_tasks'])>8 or any(t not in [f't{i}' for i in range(1,9)] for t in react['observed_tasks']): raise ValueError('PLAN_INVALID')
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
        if 'result_contract' in t:
            from .expert_contract import valid_audit
            if not valid_audit(t['result_contract']):raise ValueError('PLAN_INVALID')
        for field in ('reanalysis_of','superseded_by'):
            if field in t and (t[field] not in [r['id'] for r in metadata['tasks']] or t[field]==t['id']):raise ValueError('PLAN_INVALID')
        if t.get('completion', 'ANSWER_OR_EXPLICIT_GAP') not in ('ANSWER_OR_EXPLICIT_GAP', 'EVIDENCE_ONLY'): raise ValueError('PLAN_INVALID')
        if t.get('id') not in tuple(f't{i}' for i in range(1,9)) or t['id'] in ids or t.get('expert') not in EXPERTS or t.get('skill') not in skills: raise ValueError('PLAN_INVALID')
        ids.append(t['id']); spec=skills[t['skill']]
        if t.get('skill_version')!=spec['version'] or t['expert'] not in spec['allowed_experts'] or t.get('domain') not in spec['domains'] or t.get('initiator')!='coordinator' or t.get('recipient')!=t['expert']: raise ValueError('PLAN_INVALID')
        if t.get('status') not in ('PLANNED','RUNNING','COMPLETE','NO_EVIDENCE','FAILED','SKIPPED','CANCELLED') or t.get('on_failure') not in ('continue','skip_dependents'): raise ValueError('PLAN_INVALID')
        from .routing import ACTIONS
        if t.get('action') not in ACTIONS or not isinstance(t.get('depends_on'),list) or any(d not in tuple(f't{i}' for i in range(1,9)) for d in t['depends_on']): raise ValueError('PLAN_INVALID')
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


def debit_budget(row, key):
    """Debit a locked question. The caller persists it in the current transaction."""
    defaults = {'llm_remaining': ('llm', 12), 'tool_remaining': ('tools', 8)}
    legacy, default = defaults[key]
    remaining = row.budget.get(key, row.budget.get(legacy, default))
    if remaining <= 0:
        raise ValueError('BUDGET_EXHAUSTED')
    row.budget = {**row.budget, key: remaining - 1}


def save_orchestration(question_id, metadata, *, attempt=None, charge_key=None):
    data=diagnostic_projection(metadata)
    from .audit_buffer import current_buffer
    from contextlib import nullcontext
    buffer=current_buffer()
    if buffer: buffer.drain()
    with buffer.lock if buffer else nullcontext(), transaction.atomic():
        row=CyberQuestion.objects.select_for_update().select_related('user').filter(pk=question_id,state='RUNNING').first()
        if row is None:
            raise ValueError('CANCELLED')
        require_eligible(row.user)
        from django.utils import timezone
        if row.deadline_at and row.deadline_at<=timezone.now(): raise ValueError('DEADLINE_EXCEEDED')
        if attempt is not None and not CyberJob.objects.filter(kind='QUESTION',object_id=str(row.pk),state='RUNNING',attempts=attempt,lease_until__gt=timezone.now()).exists():
            raise ValueError('CANCELLED')
        if row.orchestration and row.orchestration.get('plan_digest') != data['plan_digest']:
            old = row.orchestration
            revisions = data.get('react', {}).get('revisions', [])
            previous = old.get('react', {}).get('revisions', [])
            if len(revisions) != len(previous)+1 or revisions[:-1] != previous or revisions[-1].get('previous_digest') != old['plan_digest'] or revisions[-1].get('digest') != data['plan_digest']:
                raise ValueError('PLAN_INVALID')
            if len(data['tasks'])<=len(old['tasks']) or [t['id'] for t in data['tasks'][:len(old['tasks'])]] != [t['id'] for t in old['tasks']]:
                raise ValueError('PLAN_INVALID')
            if revisions[-1]['added_tasks'] != [t['id'] for t in data['tasks'][len(old['tasks']):]]:
                raise ValueError('PLAN_INVALID')
            for task,updated in zip(old['tasks'],data['tasks']):
                if task['status'] != 'PLANNED' and task != updated:
                    # Append a checked backlink only; never rewrite completed inputs/status/results.
                    target=next((t for t in data['tasks'][len(old['tasks']):]
                        if t['id']==updated.get('superseded_by') and t.get('reanalysis_of')==task['id']),None)
                    if ('superseded_by' in task or target is None or
                            {k:v for k,v in updated.items() if k!='superseded_by'}!=task or
                            any(target[k]!=task[k] for k in ('expert','skill','domain','time','completion'))):
                        raise ValueError('PLAN_INVALID')
                if task['status']=='PLANNED' and {k:v for k,v in task.items() if k!='depends_on'} != {k:v for k,v in updated.items() if k!='depends_on'}:
                    raise ValueError('PLAN_INVALID')
        fields = ['orchestration']
        if charge_key is not None:
            debit_budget(row, charge_key)
            fields.append('budget')
        if buffer: buffer.flush(checkpoint=True)
        row.orchestration=data
        row.save(update_fields=fields)
