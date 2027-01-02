"""Build bounded expert requests without database access or model calls."""
import json
import re
from dataclasses import dataclass

from . import prompts, providers
from .evidence_dates import model_facts


@dataclass(frozen=True)
class ExpertRequest:
    messages: list
    proof: dict
    handles: dict
    fast: bool
    quick: bool
    lookup: bool
    rule_lookup: bool
    conditional: bool
    records: bool
    statute_lookup: bool
    disclosure: bool


def build_request(*, question, expert, spec, item, task_context, dependencies, task_specs):
    action = spec.action
    from .evidence import packet, model_packet
    from .expert_contract import CONDITIONAL_LIMIT, GAP_GUIDANCE
    # Only one copy of own evidence goes over the wire. Dependency summaries
    # retain upstream conclusions and OCR/image context, never proof by themselves.
    payload={'question':action.query or question,
        'time':task_context['time'],'entities':task_context['entities'],
        'dependency_results':[{'status':d['status'],'text':d['text'][:200]+'\n（材料节选。）',
            'sources':[{'source_id':s['source_id'],'images':[
                {'media_id':img['media_id']} for img in s.get('images',[])[:2]]} for s in d['sources']]} for d in task_context['dependency_results']],
        'evidence_dates':model_facts(item['date_evidence'])}
    system_prompt=prompts.expert(expert.id,dates=bool(item['date_evidence']))
    case_lookup = (action.domain == 'CASE' and
        any(w in question for w in ('传票','判决书','裁定书','起诉状')) and
        not any(w in question for w in ('责任','期限','生效','送达','违法','分析','如何处理','上诉')))
    concise = bool(len(task_specs) == 1 and not spec.depends_on and
                   case_lookup and len(question) <= 160)
    evidence_law = (expert.id == 'legal' and bool(spec.depends_on)
                    and any(d.get('materials') for d in dependencies)
                    and all(t.expert in ('case','public') or (t.expert == 'legal' and t.completion == 'EVIDENCE_ONLY')
                            for t in task_specs if t.id in spec.depends_on))
    conditional = evidence_law and {'public', 'case'} <= {
        t.expert for t in task_specs if t.id in spec.depends_on}
    if conditional:
        from .evidence import legal_materials
        system_prompt = prompts.conditional_opinion(dates=bool(item['date_evidence']))
        ordered = legal_materials(item['materials'], dependencies)
        # Keep qualifications in the first excerpt. A later lookup may
        # return the exact same evidence, including the same media.
        if all(t.completion == 'EVIDENCE_ONLY' for t in task_specs if t.id in spec.depends_on):
            seen_summaries = {}
            for position, summary in enumerate(payload['dependency_results'], 1):
                key = json.dumps(summary, ensure_ascii=False, sort_keys=True)
                if key in seen_summaries:
                    summary['text'] = f"与第{seen_summaries[key]}项材料节选相同。"
                else:
                    seen_summaries[key] = position
    elif evidence_law:
        system_prompt += prompts.LEGAL_DEPENDENCIES
        system_prompt += GAP_GUIDANCE
        system_prompt += prompts.LEGAL_REFERENCES
    if concise:
        system_prompt = prompts.case_records(dates=bool(item['date_evidence']))

    def build_proof(maximum):
        return (packet(ordered, maximum=maximum) if conditional else
                packet(item['materials'], dependencies, maximum=maximum))
    maximum = 12000
    proof = build_proof(maximum)
    disclosure_rule = (expert.id == 'legal' and len(task_specs) == 1
                       and not item['date_evidence'] and not item.get('partial')
                       and not proof['omitted'] and len(question) <= 100
                       and re.search('公开|公示|查阅|知情权|披露', question)
                       and re.search('权利|有权|能否|可以|义务|依据|应当', question)
                       and not re.search('争议|追责|违法|诉讼|违约|拒绝|赔偿|对比|分析|怎么办|送达', question)
                       and any(src['article'] and src['coverage'] == 'full_passage'
                               and any(re.search('公开|公布|公示|查阅|披露', q['text']) for q in src['quotes'])
                               for src in proof['sources']))
    if disclosure_rule:
        system_prompt += prompts.DISCLOSURE
    named_clause = (action.domain == 'LAW' and all(m.get('article') for m in item['materials'])
                    and len({m['source_id'] for m in item['materials']}) == 1
                    and (('条' in action.query and len(item['materials']) == 1)
                         or ('《' in action.query and '哪些' in action.query)))
    fast = (len(task_specs) == 1 and (named_clause or (action.domain in ('public_info', 'GENERAL')
            and action.action in ('search', 'knowledge'))) and not item['date_evidence']
            and not item.get('partial') and len(question) <= 80
            and not any(word in question for word in (
                '对比', '比较', '分析', '原因', '为什么', '建议', '如何处理', '怎么办',
                '是否合法', '违法', '责任', '争议', '合同', '送达', '决定书')))
    lookup = (fast and action.domain == 'public_info' and not proof['omitted']
              and any(word in question for word in ('通知', '公告', '声明', '答复', '纪要', '公示'))
              and any(word in question for word in (
                  '多少', '几', '哪天', '哪类', '哪种', '哪里', '何处', '谁', '何时', '什么时候')))
    rule_lookup = (fast and named_clause and expert.id == 'legal'
                   and not proof['omitted']
                   and (any(word in question for word in ('谁', '哪些', '是否包括'))
                        or ('条' in question and '能' in question
                            and question.rstrip('？?。').endswith('吗'))))
    if lookup or rule_lookup:
        system_prompt = prompts.document_lookup(rule=rule_lookup)
        if rule_lookup:
            system_prompt += prompts.RULE_EXTRACT
        if lookup and any(word in question for word in ('哪类', '哪种', '面向', '对象')):
            system_prompt += prompts.AUDIENCE
    elif fast and not concise:
        system_prompt += prompts.QUICK
    # 材料被裁剪时只向模型说明覆盖范围，由模型自行组织自然语言说明，不使用固定提示句。
    if item.get('partial'):
        payload['coverage']={'provided':len(item['materials']),'truncated':True}
        if concise:
            system_prompt += prompts.CASE_LIMIT
        elif conditional:
            system_prompt += prompts.CONDITIONAL_COVERAGE
        else:
            system_prompt += prompts.COVERAGE
    # Reserve room for a corrective turn without changing the quote handles.
    message_limit = CONDITIONAL_LIMIT if conditional else (14000 if lookup or rule_lookup or concise else 15000)
    while True:
        payload['evidence_packet'], handles = model_packet(proof)
        messages = [{'role':'system','content':system_prompt},
                    {'role':'user','content':json.dumps(payload,ensure_ascii=False,separators=(',',':'))}]
        if len(json.dumps(messages,ensure_ascii=False)) <= message_limit:
            break
        maximum -= 500
        if maximum < 2500:
            raise providers.ProviderError('EVIDENCE_MESSAGE_BUDGET')
        proof = build_proof(maximum)
    statute_lookup = (fast and named_clause and expert.id == 'legal'
        and not spec.depends_on and not spec.reanalysis_of
        and not proof['omitted'])
    return ExpertRequest(
        messages=messages, proof=proof, handles=handles, fast=fast,
        quick=bool(fast or concise or evidence_law or disclosure_rule),
        lookup=lookup, rule_lookup=rule_lookup, conditional=conditional,
        records=concise, statute_lookup=statute_lookup,
        disclosure=bool(disclosure_rule and not rule_lookup and '业主' in question
                        and re.search('有权|能否|可以|权利|知情权', question)),
    )
