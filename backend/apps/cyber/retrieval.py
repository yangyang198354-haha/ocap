"""Read-only skill execution and evidence preparation for one graph task."""
import json
import time
from datetime import date

from django.db import close_old_connections

from . import providers
from .contracts import current_budget, measured_sql
from .observability import scope
from .permissions import require_eligible
from .skills import business_source, validate_sources


@measured_sql
def retrieve_task(task, *, spec, question, budget, plan, context, attempt, trace, public_codes):
    action, expert = task
    tick = time.monotonic()
    token_worker = current_budget.set(budget)
    from .observability import emit_process, safe_code
    observation_token_worker=scope.set((question.pk,attempt,'retrieve',spec.id))
    tool_started=False
    def tool_event(status,code=None,count=0):
        emit_process(question.pk,attempt=attempt,event={'kind':'tool','stage':'retrieve','task_id':spec.id,'expert':spec.expert,'skill':spec.skill,'status':status,'code':code,'hit_count':count,'elapsed_ms':min(1000000,int((time.monotonic()-tick)*1000))})
    try:
        from .skill_registry import validate_assignment
        validate_assignment(spec, plan)
        budget.check()
        require_eligible(question.user)
        if action.action in ('selfintro', 'clarify'):
            return {'action': action, 'expert': expert, 'materials': [], 'sources': [], 'error': None}
        if action.action == 'rewrite':
            original = next(turn for turn in context['turns'] if turn['origin_question_id'] == action.origin_question_id)
            validate_sources(question.user, original['source_refs'])
            return {'action': action, 'expert': expert, 'materials': [{'source_id':'history:'+action.origin_question_id,
                    'locator':action.origin_question_id,'title':'已审核历史答复节选','text': original['text'],
                    'notice': '仅改写已审核历史答案节选，禁止补充事实'}],
                    'sources': original['source_refs'], 'error': None}
        query = action.query or question.question
        tool_event('RUNNING')
        tool_started=True
        metrics = []
        start, end = (date.fromisoformat(action.time[key]) if action.time and action.time[key] else None for key in ('start', 'end'))
        if 'business' in expert.tools:
            from .skill_registry import execute_skill
            rows=execute_skill(spec,user=question.user,budget=budget,plan=plan,fallback_question=question.question)
            from .temporal import committee_activity
            timeline = (len(plan.tasks) == 1 and action.domain == 'public_info' and start and end
                        and not spec.depends_on and not action.evidence_only
                        and committee_activity(question.question) and committee_activity(query)
                        and all(r.get('title') and len(r['title']) <= 120 and r.get('source_date') for r in rows))
            if timeline and rows:
                # Only dates and titles are presented. Keep full source versions
                # separately for ACL, OCR and revocation checks at publication.
                partial = len(rows) > 16 or any(r.get('activity_incomplete') for r in rows)
                sources = [business_source(action.domain, r) for r in rows[:16]]
                materials = [{k:s[k] for k in ('source_id','locator','title','source_date')} for s in sources]
                budget.check()
                trace('retrieve', expert=expert.id, tool=expert.tools[0], count=len(materials),
                      elapsed=int((time.monotonic()-tick)*1000), metrics=metrics)
                tool_event('COMPLETE',count=len(materials))
                return dict(action=action, expert=expert, materials=materials, sources=sources,
                            error=None, partial=partial, timeline=True, periods=[],
                            labels={s['source_id']:s['title'] for s in sources})
            sources = list(spec.source_refs) if spec.skill=='public_passage' else [business_source(action.domain, row) for row in rows]
            materials = [{**source, 'text': row['text'] if row.get('evidence_version') == 2 else json.dumps(row, ensure_ascii=False, default=str),
                **({'matched_passages':row['matched_passages']} if row.get('matched_passages') else {}),
                **({'date_evidence':row['date_evidence']} if row.get('date_evidence') else {})} for source, row in zip(sources, rows)]
            if expert.id == 'finance':
                from .finance import material_text
                materials = [{**source, 'text': material_text(action.domain, row)}
                             for source, row in zip(sources, rows)]
            from .evidence import prepare
            materials=[prepare(m,query=query) if not row.get('passage_quotes') else
                {**m,'text':'\n'.join(q['text'] for q in row['passage_quotes']),
                 'evidence_quotes':row['passage_quotes']} for m,row in zip(materials,rows)]
            if action.domain == 'public_info' and not action.evidence_only:
                # The packet already carries the original quotes. Do not
                # evict a long OCR post for duplicating its full raw text.
                for material in materials:
                    if len(material['text']) > 1200:
                        material['text'] = material['text'][:1200] + '\n（公告节选）'
            if action.evidence_only:
                # Keep image identities, not repeated content hashes, in the model material budget.
                materials=[{k:v for k,v in m.items() if k not in ('images','evidence_version')} |
                    {'image_ids':[img['media_id'] for img in source.get('images',[])],
                     'text':m['text'][:1200]+ ('\n（该公告文字为节选，未覆盖全部内容。）' if len(m['text'])>1200 else '')}
                    for m,source in zip(materials,sources)]
                while len(json.dumps(materials, ensure_ascii=False)) > 6000 and len(materials) > 1:
                    materials.pop(); sources.pop()
            labels = {source['source_id']: str(row.get('title') or row.get('reason') or action.query or action.domain)[:100]
                      for source, row in zip(sources, rows)}
            if expert.id == 'finance':
                labels = {src['source_id']:src['title'] for src in sources}
            periods = [(row['id'], row['period_start'], row['period_end']) for row in rows] if action.domain == 'finance_summary' else []
        else:
            from .skill_registry import execute_skill
            hits=execute_skill(spec,user=question.user,budget=budget,plan=plan,fallback_question=question.question)
            metrics = [{'cosine': round(hit.cosine, 6), 'coverage': round(hit.coverage, 6)} for hit in hits]
            titles = {hit.document_id: hit.title for hit in hits}
            sources = [{'source_id': f'{hit.document_id}:{hit.revision}', 'kind': action.domain,
                        'locator': hit.locator, 'source_date': str(hit.source_date) if hit.source_date else None,
                        'title': (titles.get(hit.document_id) or '')[:120] or None, 'url': None,
                        **({'article': hit.article, 'chunk_ids': list(hit.chunk_ids), 'excerpt_hash': hit.excerpt_hash} if hit.article else {})} for hit in hits]
            materials = [{**source, 'text': hit.text} for source, hit in zip(sources, hits)]
            from .evidence import prepare
            materials=[prepare(m,query=query) for m in materials]
            labels = {source['source_id']: titles[hit.document_id][:100] for source, hit in zip(sources, hits)}
            periods = []
        budget.check()
        trace('retrieve', expert=expert.id, tool=expert.tools[0], count=len(materials),
              elapsed=int((time.monotonic() - tick) * 1000), metrics=metrics)
        tool_event('COMPLETE',count=len(materials))
        return {'action': action, 'expert': expert, 'materials': materials, 'sources': sources, 'error': None,
                'labels': labels, 'periods': periods}
    except providers.ProviderError as error:
        code = str(error) if str(error) in public_codes else 'PROVIDER_UNAVAILABLE'
        if tool_started:tool_event('FAILED',safe_code(code))
        trace('retrieve', expert=expert.id, tool=expert.tools[0], error=code)
        return {'action': action, 'expert': expert, 'materials': [], 'sources': [], 'error': code}
    except Exception as error:
        if tool_started:tool_event('FAILED',safe_code(str(error)) if isinstance(error,ValueError) else 'INTERNAL_ERROR')
        raise
    finally:
        current_budget.reset(token_worker)
        scope.reset(observation_token_worker)
        close_old_connections()
