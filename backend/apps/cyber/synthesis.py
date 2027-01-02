"""Optional evidence-grounded synthesis, bounded by the shared execution budget."""
from . import prompts
import json
from . import providers
from .privacy import alias


def synthesis_reason(question, evidence):
    experts = {item['expert'].id for item in evidence if item['expert'].id != 'coordinator'}
    if len(experts) < 2:
        return None
    for reason, words in (('conflict', ('冲突', '矛盾', '是否一致')), ('comparison', ('对比', '比较')),
                          ('advice', ('下一步', '怎么办', '建议')), ('combined', ('结合', '综合', '关系'))):
        if any(word in question for word in words):
            return reason
    return None


def should_synthesize(question, evidence):
    return synthesis_reason(question, evidence) is not None


def synthesize(question, sections, evidence, entity_map, budget, limitations=None):
    """Reject malformed or invented references; caller retains the original sections."""
    budget.check()
    # Reserve calls for output entity discovery (including repair) and final review.
    if not budget.can_start(calls=1, reserve=4, seconds=20):
        return None, 'synthesis_budget'
    allowed = {source['source_id'] for item in evidence for source in item['sources']}
    from .evidence import review_packet
    payload = {'question': question, 'experts': sections,'evidence':review_packet(evidence)}
    if limitations:
        payload['limitations'] = limitations
    messages = [{'role': 'system', 'content':
        prompts.SYNTHESIS
        + (prompts.SYNTHESIS_LIMITS if limitations else '')},
        {'role': 'user', 'content': alias(json.dumps(payload, ensure_ascii=False), entity_map)}]
    from .persona import persona_instruction
    messages[0]['content'] += persona_instruction()
    from .prompts import identity
    from .performance import update_current
    update_current(**identity('synthesis',messages[0]['content']))
    if len(json.dumps(messages, ensure_ascii=False)) > 16000:
        return None, 'synthesis_size'
    try:
        reserve_token = providers.current_reserve.set(3)
        try:
            result = json.loads(providers.chat(messages))
        finally:
            providers.current_reserve.reset(reserve_token)
        if not isinstance(result, dict) or set(result) != {'facts', 'judgments', 'suggestions', 'uncertainties'}:
            raise ValueError()
        lines = []
        for key, title in (('facts', '已确认事实'), ('judgments', '分析判断'), ('suggestions', '建议')):
            rows = result[key]
            if not isinstance(rows, list) or len(rows) > 10:
                raise ValueError()
            items = []
            for row in rows:
                if not isinstance(row, dict) or set(row) != {'text', 'sources'} or not isinstance(row['text'], str) or not 1 <= len(row['text']) <= 1200:
                    raise ValueError()
                refs = row['sources']
                if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) or ref not in allowed for ref in refs):
                    raise ValueError()
                items.append(row['text'])
            if items:
                lines.append(title + '：\n' + '\n'.join(items))
        unknowns = result['uncertainties']
        if not isinstance(unknowns, list) or len(unknowns) > 10 or any(not isinstance(value, str) or not 1 <= len(value) <= 1200 for value in unknowns):
            raise ValueError()
        if unknowns:
            lines.append('尚需核实：\n' + '\n'.join(unknowns))
        text = '\n\n'.join(lines)
        if not lines or len(text) > 6000:
            raise ValueError()
        return text, 'synthesis_complete'
    except (providers.ProviderError, ValueError, TypeError, KeyError):
        # Budget exhaustion/cancellation must not be swallowed as a model failure.
        budget.check()
        return None, 'synthesis_fallback'
