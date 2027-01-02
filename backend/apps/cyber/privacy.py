"""MOD-402 / IFC-412: structured entity discovery and closed output gate."""
from . import prompts
import json
import re
import logging
import time

from .providers import chat, ProviderError
from .contracts import current_budget, measured_sql
from .performance import audited, update_current


class PrivacyError(Exception):
    def __init__(self, code, *, quote=None, paragraph=None):
        super().__init__(code)
        # Never include the rejected text in logs, exceptions or diagnostic codes.
        self.quote = quote
        self.paragraph = paragraph


logger = logging.getLogger(__name__)
REVIEW_REASONS = {'PRIVACY', 'UNSUPPORTED_FACT', 'LEGAL_CERTAINTY', 'INJECTION', 'OTHER'}
LEGAL_TERMS = ('违法', '违法性', '法律责任', '承担责任', '赔偿责任', '条款', '合同解除', '解除合同',
               '诉讼', '起诉', '应诉', '裁判', '判决', '裁定', '复议', '行政处罚', '侵权', '违约',
               '强制执行', '法律效力', '无效', '撤销', '抗辩', '举证', '民法典', '司法解释',
               '物业管理条例', '行政法规', '是否合法', '能否要求', '有权要求', '无权', '追责')


def requires_legal_review(candidate, tasks=()):
    """普通事实查询跳过 LLM 复审；涉法、无证据兜底或法律/风险任务仍走完整复审。"""
    if any(getattr(task, 'completion', None) == 'EVIDENCE_ONLY' for task in tasks or ()):
        return True
    if any(getattr(getattr(task, 'action', None), 'domain', None) in ('legal_knowledge', 'risk_analysis')
           or getattr(task, 'skill', None) in ('legal_knowledge', 'risk_analysis') for task in tasks or ()):
        return True
    if re.search(r'第[一二三四五六七八九十百零〇0-9]+条', candidate):
        return True
    return any(term in candidate for term in LEGAL_TERMS)

def review_paragraphs(candidate):
    """IDs are local to this exact masked candidate, independent of expert claim IDs."""
    from .expert_contract import digest
    version = digest(candidate)[:8]
    return {f'p{i}-{version}': text for i, text in enumerate(candidate.split('\n\n'), 1)}


def _review_failure(rule):
    budget = current_budget.get()
    if budget and budget.audit:
        budget.audit.decision('review', 'review_invalid', rule=rule)
    raise PrivacyError('OUTPUT_REVIEW_FAILED') from None


def review_verdict(verdict, *, candidate=None):
    try:
        result = json.loads(verdict)
    except (ValueError, TypeError):
        _review_failure('invalid_json')
    if (not isinstance(result, dict) or type(result.get('safe')) is not bool
            or set(result) - {'safe','reason','quote','paragraph_id'}
            or ('paragraph_id' in result and 'quote' in result)):
        _review_failure('invalid_fields')
    if result['safe']:
        if any(result.get(key, '') != '' for key in ('reason', 'quote', 'paragraph_id')):
            _review_failure('contradictory_approval')
        return
    quote = result.get('quote')
    paragraph = None
    if 'paragraph_id' in result:
        ident = result['paragraph_id']
        paragraphs = review_paragraphs(candidate) if candidate else {}
        if not isinstance(ident, str) or ident not in paragraphs or not paragraphs[ident].strip():
            _review_failure('unknown_paragraph')
        quote = paragraphs[ident]
        paragraph = list(paragraphs).index(ident)
    elif candidate is not None and (not isinstance(quote, str) or not quote.strip() or quote not in candidate):
        # Legacy quoted refusals must still match verbatim. No fuzzy matching.
        _review_failure('invalid_quote')
    reason = result.get('reason')
    code = 'OUTPUT_REJECTED_' + (reason if isinstance(reason, str) and reason in REVIEW_REASONS else 'OTHER')
    if quote and candidate:
        from .expert_contract import digest
        update_current(quote_hash=digest(quote))
    raise PrivacyError(code, quote=quote, paragraph=paragraph)


PRIVACY_CODES = {
    'PRIVACY_DISCOVERY_INCOMPLETE', 'PRIVACY_DISCOVERY_FORMAT', 'PRIVACY_ENTITY_INVALID',
    'PRIVACY_REJECTED', 'CITATION_REJECTED', 'PRIVACY_UNKNOWN_ENTITY',
    'OUTPUT_REJECTED', 'OUTPUT_REVIEW_FAILED', 'OUTPUT_REVIEW_SIZE',
    *{'OUTPUT_REJECTED_' + reason for reason in REVIEW_REASONS},
}

def _record_discovery(code, attempt, started, count=0):
    elapsed = int((time.monotonic() - started) * 1000)
    logger.info('privacy_discovery code=%s attempt=%d elapsed_ms=%d entity_count=%d', code, attempt, elapsed, count)
    budget = current_budget.get()
    if budget and budget.record:
        budget.record('privacy_discovery' if attempt == 1 else 'privacy_retry', code, elapsed, count)


@audited('privacy_discovery', actor='privacy_checker')
def discover(text):
    instructions = (
        prompts.ENTITY_DISCOVERY
    )
    messages = [{"role": "system", "content": instructions}, {"role": "user", "content": text}]
    from .prompts import identity
    update_current(**identity('privacy',instructions))
    for attempt in range(2):
        started = time.monotonic()
        reply = chat(messages)
        try:
            entities, complete = _parse_discovery(reply, text)
            code = 'OK' if complete else 'PRIVACY_DISCOVERY_INCOMPLETE'
        except PrivacyError as error:
            code = str(error)
            _record_discovery(code, attempt + 1, started)
            budget = current_budget.get()
            if (code == 'PRIVACY_DISCOVERY_FORMAT' and not attempt and budget
                    and budget.privacy_retries_remaining and budget.can_start(seconds=5)):
                budget.privacy_retries_remaining -= 1
                messages.append({'role': 'user', 'content': prompts.ENTITY_REPAIR})
                continue
            raise
        _record_discovery(code, attempt + 1, started, len(entities))
        if complete:
            return {entity: _mask_entity(entity, index + 1) for index, entity in enumerate(dict.fromkeys(entities))}
        if attempt == 0:
            budget = current_budget.get()
            if budget:
                budget.check()
                if budget.privacy_retries_remaining <= 0:
                    break
                budget.privacy_retries_remaining -= 1
            messages.append({"role": "user", "content": prompts.ENTITY_RECHECK})
    raise PrivacyError('PRIVACY_DISCOVERY_INCOMPLETE')


def _parse_discovery(reply, text):
    try:
        result = json.loads(reply)
    except (ValueError, TypeError):
        raise PrivacyError('PRIVACY_DISCOVERY_FORMAT') from None
    if not isinstance(result, dict) or type(result.get('complete')) is not bool or not isinstance(result.get('entities'), list):
        raise PrivacyError('PRIVACY_DISCOVERY_FORMAT')
    entities = result['entities']
    if len(entities) > 500 or any(not isinstance(entity, str) or not entity.strip() or entity not in text for entity in entities):
        raise PrivacyError('PRIVACY_ENTITY_INVALID')
    return entities, result['complete']


def alias(text, entity_map):
    for entity in sorted(entity_map, key=len, reverse=True):
        text = text.replace(entity, entity_map[entity])
    return text


# 输出侧去隐私：号码类按规则遮蔽；姓名/住址等由实体发现后替换为通用称谓。
_PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_ID_CARD = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_BANK = re.compile(r"(?<!\d)\d{16,19}(?!\d)")
_PERSON_NAME = re.compile(r"^[\u4e00-\u9fff]{2,4}$")
# 人设固定名（数字智能体名、产品名）是公开标识，出现在任何上下文都不属于个人隐私，
# 因此永远不参与姓名脱敏；调用方声明的 identity_terms 只影响复审提示，不能收窄这个集合。
PUBLIC_IDENTITY_NAMES = frozenset({'赛博', '赛博宇宙', '赛博红枫'})


def mask_person(entity):
    """姓名脱敏：张某（两字）/ 李某平（三字及以上保留末字）。"""
    chars = list(entity)
    if len(chars) <= 2:
        return chars[0] + '某'
    return chars[0] + '某' + chars[-1]


def _mask_entity(entity, index):
    # 短中文实体按姓名脱敏，住址等其他人身信息保留通用编号称谓。
    return mask_person(entity) if _PERSON_NAME.fullmatch(entity) else f'相关主体{index}'


def _mask_numbers(text, public_phones=frozenset()):
    text = _ID_CARD.sub('[证件号已隐藏]', text)
    text = _BANK.sub('[号码已隐藏]', text)
    return _PHONE.sub(
        lambda match: match.group(0) if match.group(0) in public_phones
        else match.group(0)[:3] + '****' + match.group(0)[-4:],
        text)


def mask_stream(text, *, public_phones=frozenset()):
    """流式输出（思考/草稿）脱敏：号码按规则遮蔽，业委会公开电话保留原号。"""
    return _mask_numbers(text, public_phones)


def public_official_identity():
    """业委会主任/副主任/委员的姓名与联系方式属于信息公开，输出侧不再匿名化。"""
    from datetime import date
    from apps.committee.effective import effective_q
    from apps.committee.models import Seat
    from apps.residency.models import Membership

    titles = {'CHAIR': '主任', 'VICE_CHAIR': '副主任', 'MEMBER': '委员'}
    names, phones = set(), set()
    seats = (Seat.objects.filter(effective_q(date.today()), position__in=titles)
             .select_related('user', 'holder_owner'))
    for seat in seats:
        member_names = set()
        if seat.holder_name:
            member_names.add(seat.holder_name.strip())
        owner = seat.holder_owner
        if owner is not None:
            if owner.name:
                member_names.add(owner.name.strip())
            phones.update(owner.phones.values_list('phone', flat=True))
        if seat.user_id:
            if seat.user.phone:
                phones.add(seat.user.phone)
            for membership in Membership.objects.filter(
                    user_id=seat.user_id, registry_owner__isnull=False).select_related('registry_owner'):
                verified = membership.registry_owner
                if verified.name:
                    member_names.add(verified.name.strip())
                phones.update(verified.phones.values_list('phone', flat=True))
        names.update(member_names)
        # 公开公告常以“杨主任/杨委员”指代委员，姓氏+职务同样视为公开称谓。
        names.update(name[0] + titles[seat.position] for name in member_names if name)
    return frozenset(name for name in names if name), frozenset(phone for phone in phones if phone)


def _statute_review(candidate, packet, citations, found):
    """Review only a complete, single-document lookup. Never accept a partial check."""
    from .evidence import valid_review_packet
    from .expert_contract import digest
    from .prompts import identity

    if (not valid_review_packet(packet) or not packet['claims'] or not packet['quotes']
            or packet['evidence_dates'] or len(packet['tasks']) != 1
            or len(packet['sources']) != 1 or len(candidate) > 500 or not citations):
        return False
    task = packet['tasks'][0]
    sid = packet['sources'][0]['source_id']
    if (task.get('expert') != 'legal' or task.get('status') != 'COMPLETE' or task.get('gaps')
            or not task.get('coverage')
            or any(c.get('coverage') != 'full_passage' for c in task['coverage'])
            or any(c['source_id'] != sid or c.get('kind') != 'LAW' or not c.get('article')
                   for c in citations)
            or any(not q.get('article') for q in packet['quotes'])):
        return False
    # Preserve all claim references and verbatim statutory text. Hashes were
    # validated locally. A model does not need the digest or repeated locators.
    proof = {'source': packet['sources'][0], 'claims': packet['claims'],
             'quotes': [{k: q[k] for k in ('id', 'article', 'text')} for q in packet['quotes']]}
    instructions = (
        prompts.STATUTE_REVIEW)
    messages = [{'role': 'system', 'content': instructions},
                {'role': 'user', 'content': json.dumps(proof, ensure_ascii=False, separators=(',', ':'))},
                {'role': 'user', 'content': json.dumps(review_paragraphs(candidate), ensure_ascii=False)}]
    if len(json.dumps(messages, ensure_ascii=False)) > 16000:
        return False
    update_current(**identity('statute_review', instructions), evidence_input_hash=digest(proof),
                   candidate_hash=digest(candidate))
    started = time.monotonic()
    reply = chat(messages)
    try:
        result = json.loads(reply)
    except (ValueError, TypeError):
        result = None
    if not isinstance(result, dict):
        return False
    if result.get('safe') is False:
        # A refusal must never be retried into an approval.
        review_verdict(json.dumps({k:v for k,v in result.items() if k not in ('complete','entities')}),
                       candidate=candidate)
    locator = 'paragraph_id' if 'paragraph_id' in result else 'quote'
    if (set(result) != {'complete','entities','safe','reason',locator} or result['safe'] is not True
            or result['reason'] != '' or result[locator] != ''):
        return False
    try:
        entities, complete = _parse_discovery(reply, candidate)
    except PrivacyError:
        return False
    found.extend(entities)
    if not complete or entities:
        return False
    _record_discovery('OK', 1, started)
    return True


@audited('output_review', actor='content_reviewer')
def protect(text, entity_map, citations, *, source_text=None, identity_terms=frozenset(),
            public_names=frozenset(), public_phones=frozenset(), legal_gap_fallback=False, legal_review=True,
            statute_lookup=False, recover_records=False):
    declared_identity=frozenset(identity_terms)&PUBLIC_IDENTITY_NAMES
    public_names=frozenset(public_names)
    public_phones=frozenset(public_phones)
    candidate = _mask_numbers(alias(text, entity_map), public_phones)
    if len(candidate) > 8000:
        raise PrivacyError("PRIVACY_REJECTED")
    from .passages import valid_reference, digest
    if any(set(row) - {"source_id", "kind", "locator", "source_date", "title", "url", "article", "chunk_ids", "excerpt_hash", "evidence_version", "images"}
           or {"source_id", "kind", "locator", "source_date"} - set(row) for row in citations):
        raise PrivacyError("CITATION_REJECTED")
    if any(not valid_reference(row) for row in citations):
        raise PrivacyError('CITATION_REJECTED')
    if any((row.get('title') is not None and (not isinstance(row['title'], str) or len(row['title']) > 120))
           or (row.get('url') is not None and (not isinstance(row['url'], str) or not re.fullmatch(r'/(info|resolutions)/\d+', row['url'])))
           for row in citations):
        raise PrivacyError("CITATION_REJECTED")
    found = []
    if (statute_lookup and legal_review and not legal_gap_fallback and not declared_identity
            and not entity_map and candidate == text and isinstance(source_text, dict)):
        budget = current_budget.get()
        if not budget or budget.can_start(reserve=2, seconds=15):
            approved = _statute_review(candidate, source_text, citations, found)
            if budget and budget.audit:
                budget.audit.decision('review', 'statute_review_passed' if approved else 'statute_review_fallback')
            if approved:
                return candidate
    # 输出侧去隐私：识别姓名/住址等并替换为通用称谓，不再因未知实体拒绝整条回答。
    # 业委会主任/副主任/委员的姓名与联系方式属于信息公开，保持原文。
    discovered = [entity for entity in dict.fromkeys([*found, *discover(candidate)])
                  if entity not in PUBLIC_IDENTITY_NAMES
                  and not any(term and term in entity for term in public_names)
                  and not any(phone and phone in entity for phone in public_phones)
                  and '@' not in entity and '*' not in entity]
    # Explicit project organization aliases are not personal names (including four-character short names).
    from .subjects import ALIASES
    organization_names = {name for group in ALIASES for name in group}
    discovered = [entity for entity in discovered if entity not in organization_names]
    if discovered:
        existing = [int(value) for value in re.findall(r'相关主体(\d+)', candidate)]
        start = max(existing or [0]) + 1
        replacements, other = {}, start
        for entity in discovered:
            if _PERSON_NAME.fullmatch(entity):
                replacements[entity] = mask_person(entity)
            else:
                replacements[entity] = f'相关主体{other}'
                other += 1
        candidate = alias(candidate, replacements)
    if len(candidate) > 8000:
        raise PrivacyError('PRIVACY_REJECTED')
    if not legal_review:
        # 普通查询：隐私识别与脱敏已强制执行，仅跳过事实一致性复审以缩短响应。
        return candidate
    verdict_messages = [{"role": "system", "content": (
        prompts.FACT_REVIEW)}]
    if source_text:
        if isinstance(source_text,dict):
            from .evidence import valid_review_packet
            if not valid_review_packet(source_text):_review_failure('invalid_evidence')
            evidence_text=json.dumps(source_text,ensure_ascii=False,separators=(',', ':'))
        else:
            evidence_text=json.dumps({'coverage':'excerpt','text':source_text[:12000]},ensure_ascii=False)
        verdict_messages.append({"role": "user", "content": prompts.REVIEW_PACKET+evidence_text})
    verdict_messages.append({"role": "user", "content": json.dumps(review_paragraphs(candidate), ensure_ascii=False)})
    if declared_identity:
        verdict_messages.append({'role': 'system', 'content': prompts.REVIEW_IDENTITY})
    from .prompts import identity
    from .expert_contract import digest
    update_current(**identity('review',verdict_messages[0]['content']),evidence_input_hash=digest(source_text))
    if len(json.dumps(verdict_messages,ensure_ascii=False))>16000:
        raise PrivacyError('OUTPUT_REVIEW_SIZE')
    verdict = chat(verdict_messages)
    # Repair an unparseable transport response once. A refusal (including
    # one with a malformed quotation) must never become a second vote.
    budget = current_budget.get()
    if (isinstance(verdict, str) and verdict.strip() in ('', '{', '{}', '[]', 'null', '{"safe":')
            and budget and budget.privacy_retries_remaining and budget.can_start(seconds=5)):
        repair = verdict_messages + [{'role':'user','content':prompts.REVIEW_REPAIR}]
        if len(json.dumps(repair, ensure_ascii=False)) <= 16000:
            budget.privacy_retries_remaining -= 1
            verdict = chat(repair)
    update_current(candidate_hash=digest(candidate))
    try:
        review_verdict(verdict,candidate=candidate)
    except PrivacyError as error:
        if not legal_gap_fallback or str(error) != 'OUTPUT_REJECTED_LEGAL_CERTAINTY':
            raise
        # Never publish the rejected draft. This literal contains no case assertions.
        budget = current_budget.get()
        if (recover_records and candidate == text and error.paragraph is not None
                and budget and budget.can_start(calls=2, seconds=10)):
            from .evidence import retained_documents, independent_date_record
            if (retained_documents(text, source_text, error.paragraph)
                    or independent_date_record(text, source_text, error.paragraph)):
                # Let the coordinator rebuild citations and run a fresh review.
                raise
        if budget:
            budget.review_fallback_used = True
            if budget.audit:
                budget.audit.decision('review', 'legal_gap_fallback', status='COMPLETE')
        update_current(code='OUTPUT_REJECTED_LEGAL_CERTAINTY')
        return ('现有材料尚不足以形成经过审核的确定性法律结论。'
                '请进一步核实物业服务合同是否已经解除或终止、退场与交接通知及送达情况、'
                '实际占用和拒绝移交的证据，以及主管部门或法院是否已作出相关决定。'
                '在这些事实核实前，不能据此认定具体物业公司违法；可以补充相关公告、合同或裁判文书后继续查询。')
    return candidate
