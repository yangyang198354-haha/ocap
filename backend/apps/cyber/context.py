"""MOD-457: task-local context and explicit dependency provenance."""
from .skills import validate_sources


def merge_sources(*groups):
    """Keep strict SourceRef values; task materials retain their own parallel sources."""
    merged={}
    for group in groups:
        for source in group:
            from .passages import valid_reference
            if not isinstance(source,dict) or not {'source_id','kind','locator','source_date'} <= set(source) or set(source) - {'source_id','kind','locator','source_date','title','url','article','chunk_ids','excerpt_hash','evidence_version','images'} or not valid_reference(source):
                raise ValueError('SOURCE_REVOKED')
            merged[(source['source_id'],source['locator'],source.get('article'))]=dict(source)
    return list(merged.values())


def context_for_task(task, *, plan, history, results, user=None):
    from .skill_registry import validate_assignment
    validate_assignment(task,plan)
    dependencies=[]
    for ident in task.depends_on:
        result=results[ident]
        unavailable = result.get('status') in ('FAILED','SKIPPED','NO_EVIDENCE')
        sources=[] if unavailable else merge_sources(result.get('sources',[]),result.get('provenance_sources',[]))
        dependencies.append({'text':'' if unavailable else result.get('text',''),'status':result.get('status'),'sources':sources})
    if user is not None:
        validate_sources(user,merge_sources(*(d['sources'] for d in dependencies)))
    return {'query':task.action.query,'time':task.action.time,'entities':task.action.entities,'dependency_results':dependencies}
