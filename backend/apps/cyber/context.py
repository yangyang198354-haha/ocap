"""MOD-457: task-local context and explicit dependency provenance."""
from .skills import validate_sources


def merge_sources(*groups):
    """Keep strict SourceRef values; task materials retain their own parallel sources."""
    merged={}
    for group in groups:
        for source in group:
            if not isinstance(source,dict) or set(source)!={'source_id','kind','locator','source_date'}:
                raise ValueError('SOURCE_REVOKED')
            merged[(source['source_id'],source['locator'])]=dict(source)
    return list(merged.values())


def context_for_task(task, *, plan, history, results, user=None):
    from .skill_registry import validate_assignment
    validate_assignment(task,plan)
    dependencies=[]
    for ident in task.depends_on:
        result=results[ident]
        sources=merge_sources(result.get('sources',[]),result.get('provenance_sources',[]))
        if user is not None: validate_sources(user,sources)
        dependencies.append({'text':result.get('text',''),'status':result.get('status'),'sources':sources})
    return {'query':task.action.query,'time':task.action.time,'entities':task.action.entities,'dependency_results':dependencies}
