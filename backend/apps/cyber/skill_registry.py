"""MOD-455: strict trusted capability definitions; never imports user handlers."""
import json
from pathlib import Path
from .finance_intent import FINANCE_DOMAINS

_SKILLS_CACHE = {}


def load_skills():
    path = Path(__file__).with_name('definitions').joinpath('skills.json')
    try:
        mtime = path.stat().st_mtime_ns
        cached = _SKILLS_CACHE.get('skills')
        if cached is not None and cached[0] == mtime:
            return cached[1]
        raw=path.read_bytes(); rows=json.loads(raw)
        if len(raw)>32768 or not isinstance(rows,list) or not 1<=len(rows)<=24: raise ValueError()
        result={}
        from .experts import EXPERTS
        known_domains={'identity','GENERAL','CASE','LAW','RISK','public_info','resolutions',*FINANCE_DOMAINS}
        for row in rows:
            if set(row)!={'id','version','description','input_schema','output_kind','allowed_experts','domains','side_effect','failure_codes'} or row['id'] in result:
                raise ValueError()
            if row['side_effect'] not in ('READ_ONLY','ANALYSIS') or not all(isinstance(row[k],str) and 0<len(row[k])<=500 for k in ('id','version','description','output_kind')):
                raise ValueError()
            if any(not isinstance(row[k],list) or any(not isinstance(x,str) or len(x)>100 for x in row[k]) for k in ('allowed_experts','domains','failure_codes')) or not isinstance(row['input_schema'],dict): raise ValueError()
            if row['input_schema']!={'query':'string<=2000','time':'closed-date-range'}: raise ValueError()
            if any(e not in EXPERTS for e in row['allowed_experts']) or any(d not in known_domains for d in row['domains']): raise ValueError()
            result[row['id']]=row
        _SKILLS_CACHE['skills'] = (mtime, result)
        return result
    except (OSError,ValueError,TypeError,KeyError):
        raise ValueError('SKILL_INVALID') from None


def validate_assignment(task, plan):
    import hashlib
    from dataclasses import asdict
    digest=hashlib.sha256(json.dumps([asdict(t) for t in plan.tasks],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    spec=load_skills().get(task.skill)
    if digest!=plan.digest or task not in plan.tasks or not spec or (task.skill,spec['version']) not in plan.skill_versions or task.expert not in spec['allowed_experts'] or task.action.domain not in spec['domains'] or task.expert=='risk':
        raise ValueError('DELEGATION_DENIED')
    if not isinstance(task.action.query,str) or len(task.action.query)>2000: raise ValueError('SKILL_INVALID')
    if task.source_refs and (task.skill!='public_passage' or task.expert!='public' or len(task.source_refs)>4):raise ValueError('DELEGATION_DENIED')
    if task.reanalysis_of:
        original=next((t for t in plan.tasks if t.id==task.reanalysis_of),None)
        if original is None or original.reanalysis_of or original.expert!=task.expert or original.skill!=task.skill:raise ValueError('DELEGATION_DENIED')
    if task.action.time:
        from datetime import date
        start,end=(date.fromisoformat(task.action.time[k]) if task.action.time[k] else None for k in ('start','end'))
        if start and end and start>end: raise ValueError('SKILL_INVALID')
    return spec


def execute_skill(task, *, user, budget, dependency_results=(), plan, fallback_question=''):
    """Fixed read-only handler map; identity/rewrite stay with trusted coordinator."""
    from datetime import date
    from .skills import query_skill
    from .rag import search
    from .permissions import require_eligible
    validate_assignment(task,plan); budget.check(); require_eligible(user)
    a=task.action
    query=a.query or fallback_question
    start,end=(date.fromisoformat(a.time[k]) if a.time and a.time[k] else None for k in ('start','end'))
    business={'public_info','resolutions',*FINANCE_DOMAINS,'public_passage'}
    knowledge={'community_knowledge','case_knowledge','legal_knowledge'}
    if task.skill not in business|knowledge: raise ValueError('SKILL_NOT_ALLOWED')
    budget.consume('tool')
    if task.skill=='public_passage':
        if not task.source_refs:raise ValueError('DELEGATION_DENIED')
        from .evidence import fetch_passages
        return fetch_passages(user,task.source_refs,query,budget)
    if task.skill in business:
        action = a.action if a.action in ('recent', 'history', 'search') else 'recent' if not a.query else 'search'
        # 列表类保留 20 条；关键词检索只取 8 条，避免无关公告挤占材料与参考资料。
        from .temporal import committee_activity
        timeline = (a.domain == 'public_info' and start and end and not a.evidence_only
                    and action == 'search' and committee_activity(query))
        # One sentinel beyond the 16 independently cited records.
        limit = 17 if timeline else 20 if action in ('recent', 'history') else 4 if a.evidence_only else 8
        rows = query_skill(user, a.domain, query, limit=limit,
                           action=action, start=start, end=end,
                           **({'exact_subject': True, 'evidence_query': fallback_question} if a.evidence_only else {}))
        return rows
    return search(query,kind=a.domain,limit=5,**({'exact_subject': query} if a.evidence_only else {}),
                  **{k:v for k,v in (('start',start),('end',end)) if v is not None})
