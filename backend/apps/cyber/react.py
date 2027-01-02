"""Bounded coordinator decisions. Material is untrusted; only closed actions execute."""
from . import prompts
import hashlib
import json
from dataclasses import asdict, replace
from . import providers
from .routing import RouteAction, validate_route
from .planning import TaskSpec
from .experts import EXPERTS
from .skill_registry import load_skills

MAX_ROUNDS = 2
MAX_TASKS = 8
from .expert_contract import GAP_KINDS
GAPS = GAP_KINDS


def planning_observation(material):
    """Keep dated and matched excerpts once, with an explicit coverage boundary."""
    text = material.get('text', '')
    parts = [text] if text else []
    for quote in material.get('evidence_quotes', []):
        if quote['text'] not in text:
            parts.append(quote['text'])
    return {**{k: material[k] for k in ('source_id', 'title', 'article', 'source_date') if k in material},
            'text': '\n'.join(dict.fromkeys(parts)), 'coverage': 'excerpt'}


def signature(action):
    import re
    from .subjects import ALIASES
    query=action.query
    for group in ALIASES:
        for alias in sorted(group,key=len,reverse=True):query=query.replace(alias,group[0])
    query=re.sub(r'[\s，,。；;：:？?]+','',query).replace('退场','退出').replace('移交','交接')
    return hashlib.sha256(json.dumps({'domain':action.domain,'query':query,
        'time':action.time},sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def decide(question, observations, *, round_number, seen, ledger=(), remaining=None, details=None):
    messages = [{'role':'system','content':(
        prompts.EVIDENCE_PLANNER)},
        {'role':'user','content':json.dumps({'question':question,'round':round_number,
            'version':1,'observations':observations,'tried_queries':ledger,'remaining_budget':remaining},ensure_ascii=False)}]
    from .performance import update_current
    from .prompts import identity
    update_current(**identity('react',messages[0]['content']))
    if len(json.dumps(messages,ensure_ascii=False)) > 15000:
        return 'input_limit', [], []
    try:
        reply=providers.chat(messages).strip()
        if reply.startswith('```json') and reply.endswith('```'):
            reply=reply[7:-3].strip()
        raw = json.loads(reply)
        if not isinstance(raw,dict) or set(raw)-{'decision','gaps','actions','clarification'} or not {'decision','gaps','actions'}<=set(raw):
            raise ValueError()
        if raw['decision'] not in ('query','finish','ask_user') or not isinstance(raw['gaps'],list) or len(raw['gaps'])>6 or any(g not in GAPS for g in raw['gaps']):
            raise ValueError()
        if not isinstance(raw['actions'],list) or len(raw['actions'])>2:
            raise ValueError()
        if raw['decision'] != 'query':
            if raw['actions']: raise ValueError()
            if raw['decision']=='ask_user':
                clarification=raw.get('clarification')
                if not isinstance(clarification,dict) or set(clarification)!={'question','needed_items'} or not isinstance(clarification['question'],str) or not 1<=len(clarification['question'])<=500 or not isinstance(clarification['needed_items'],list) or not 1<=len(clarification['needed_items'])<=4 or any(not isinstance(v,str) or not 1<=len(v)<=200 for v in clarification['needed_items']):raise ValueError()
                if details is not None:details.update(clarification)
            return raw['decision'], raw['gaps'], []
        actions=[]
        for row in raw['actions']:
            if not isinstance(row,dict) or set(row)-{'action','domain','query','time'}:
                raise ValueError()
            action=validate_route(json.dumps({'actions':[row]})).actions[0]
            if action.domain not in ('public_info','CASE','LAW','GENERAL') or action.action not in ('search','case','legal','knowledge') or not action.query.strip():
                raise ValueError()
            action=replace(action,evidence_only=action.domain in ('public_info','CASE'))
            fingerprint=signature(action)
            if fingerprint not in seen:
                actions.append(action); seen.add(fingerprint)
        return ('query' if actions else 'no_new_query'), raw['gaps'], actions
    except (ValueError,TypeError,KeyError,providers.ProviderError):
        return 'invalid_decision', [], []


def extend(plan, actions, *, completed, passage_refs=None, reanalysis=None):
    """Only pending dependencies can change; executed task definitions remain immutable."""
    skills=load_skills()
    tasks=list(plan.tasks)
    prior=tuple(t.id for t in tasks if t.id in completed)
    # A pending cross-domain legal opinion can consume a supplemental LAW
    # search directly. Generating a second opinion from the same facts risks
    # conflicting conclusions and leaves the first opinion missing its sources.
    pending = [t for t in tasks if t.id not in completed]
    combine_law = (not reanalysis and len(pending) == 1 and pending[0].expert == 'legal'
                   and {t.expert for t in tasks if t.id in pending[0].depends_on} == {'public', 'case'})
    added=[]
    for action in actions[:max(0,MAX_TASKS-len(tasks)-(1 if reanalysis else 0))]:
        ident=f't{len(tasks)+1}'
        expert=next(e.id for e in EXPERTS.values() if action.domain in e.domains)
        refs=tuple((passage_refs or {}).get(signature(action),()))
        skill='public_passage' if refs else {'public_info':'public_info','CASE':'case_knowledge','LAW':'legal_knowledge','GENERAL':'community_knowledge'}[action.domain]
        action=replace(action,task_id=ident,depends_on=list(prior),on_failure='continue')
        collect_only = action.evidence_only or reanalysis or (combine_law and action.domain == 'LAW')
        task=TaskSpec(ident,action,expert,skill,prior,'continue',
                      'EVIDENCE_ONLY' if collect_only else 'ANSWER_OR_EXPLICIT_GAP',refs)
        tasks.append(task); added.append(task)
    if reanalysis and added and len(tasks)<MAX_TASKS:
        ident=f't{len(tasks)+1}'
        deps=tuple(dict.fromkeys((*reanalysis.depends_on,reanalysis.id,*(t.id for t in added))))
        action=replace(reanalysis.action,task_id=ident,depends_on=list(deps),on_failure='continue')
        task=TaskSpec(ident,action,reanalysis.expert,reanalysis.skill,deps,'continue',
                      'ANSWER_OR_EXPLICIT_GAP',(),reanalysis.id)
        tasks.append(task);added.append(task)
    fact_ids=tuple(t.id for t in tasks if t.completion=='EVIDENCE_ONLY')
    tasks=[replace(t,depends_on=tuple(dict.fromkeys((*t.depends_on,*fact_ids))))
           if t.id not in completed and t.completion!='EVIDENCE_ONLY' else t for t in tasks]
    digest=hashlib.sha256(json.dumps([asdict(t) for t in tasks],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return replace(plan,tasks=tuple(tasks),digest=digest,
        skill_versions=tuple((t.skill,skills[t.skill]['version']) for t in tasks)), added
