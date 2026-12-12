"""Immutable task definitions; bounded runtime revisions append new task identities."""
import hashlib
import json
from dataclasses import dataclass, asdict, replace
from .experts import EXPERTS
from .skill_registry import load_skills


@dataclass(frozen=True)
class TaskSpec:
    id: str
    action: object
    expert: str
    skill: str
    depends_on: tuple = ()
    on_failure: str = 'skip_dependents'
    completion: str = 'ANSWER_OR_EXPLICIT_GAP'
    source_refs: tuple = ()
    reanalysis_of: str | None = None


@dataclass(frozen=True)
class ExecutionPlan:
    tasks: tuple
    digest: str
    profile_version: str
    skill_versions: tuple = ()
    synthesis: bool = False
    version: str = '1.0.0'


def _collapse(actions):
    """同一动作+域的重复任务只保留第一个：路由模型常为同一检索派发多份任务，
    串行执行会把耗时和预算成倍放大（实测法律类 3 份任务累计 180s 后超时）。"""
    if len(actions) < 2:
        return actions
    referenced = {d for a in actions for d in (a.depends_on or ())}
    kept, seen = [], set()
    for action in actions:
        key = (action.action, action.domain)
        # 被 depends_on 引用的任务不能合并，否则依赖图会断。
        if key in seen and (action.task_id or '') not in referenced:
            continue
        seen.add(key)
        kept.append(action)
    ids = [a.task_id or 't%d' % (i + 1) for i, a in enumerate(kept)]
    # 合并后若出现重复或越界 id，宁可保留原计划也不要让路由整题失败。
    return kept if len(set(ids)) == len(ids) else actions


def build_plan(route_plan, *, question='', profile):
    skills=load_skills(); tasks=[]
    for i,a in enumerate(_collapse(route_plan.actions)):
        expert=next((e.id for e in EXPERTS.values() if a.domain in e.domains),None)
        skill=a.action if a.action in ('selfintro','clarify','rewrite') else {'GENERAL':'community_knowledge','CASE':'case_knowledge','LAW':'legal_knowledge'}.get(a.domain,a.domain)
        spec=skills.get(skill)
        if not spec or expert not in spec['allowed_experts'] or a.domain not in spec['domains']:
            raise ValueError('DELEGATION_DENIED')
        tasks.append(TaskSpec(a.task_id or f't{i+1}',a,expert,skill,tuple(a.depends_on),a.on_failure,
                              'EVIDENCE_ONLY' if a.evidence_only else 'ANSWER_OR_EXPLICIT_GAP'))
    prerequisites={d for t in tasks for d in t.depends_on}
    tasks=[replace(t,action=replace(t.action,evidence_only=True),completion='EVIDENCE_ONLY')
        if t.id in prerequisites and t.expert in ('public','case') else t for t in tasks]
    ids=[t.id for t in tasks]
    if not 1<=len(tasks)<=4 or len(set(ids))!=len(ids) or any(t.id not in ('t1','t2','t3','t4') or t.id in t.depends_on or any(d not in ids for d in t.depends_on) for t in tasks):
        raise ValueError('PLAN_INVALID')
    completed=set()
    for _ in tasks:
        completed.update(t.id for t in tasks if set(t.depends_on)<=completed)
    if len(completed)!=len(tasks): raise ValueError('PLAN_INVALID')
    digest=hashlib.sha256(json.dumps([asdict(t) for t in tasks],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    from .synthesis import should_synthesize
    return ExecutionPlan(tuple(tasks),digest,profile['version'],tuple((t.skill,skills[t.skill]['version']) for t in tasks),should_synthesize(question,[{'expert':EXPERTS[t.expert]} for t in tasks if t.completion != 'EVIDENCE_ONLY']))


def validate_plan(plan):
    from .skill_registry import validate_assignment
    for task in plan.tasks: validate_assignment(task,plan)
