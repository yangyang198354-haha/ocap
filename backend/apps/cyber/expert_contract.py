"""Closed internal expert results; only their checked answer reaches the user stream."""
import hashlib
import json
import re

VERSION = 1
GAP_KINDS = {'current_status','handover','service_exit','delivery','deadline','contract_status',
             'contradiction','document_coverage','rule_validity','other'}
# Reserve enough room up front to retry the identical, source-validated packet.
CONDITIONAL_RETRY = ('上一轮结构、日期或引用未通过。只依原证据重新输出四字段JSON，'
                     'answer固定为"$conditional"，现状缺口写在unverified字符串内。'
                     '最多四条claims，分别绑定quotes[].id原值。保留法律前提，不推算送达日期。')
CONDITIONAL_LIMIT = 16000 - len(json.dumps([{'role':'user','content':CONDITIONAL_RETRY}], ensure_ascii=False))
GAP_GUIDANCE = (
    '有缺口或omitted非空时status填partial。缺口格式示例'
    '{"id":"g1","kind":"current_status","state":"not_found","needed":"需核实当前情况",'
    '"blocking":false,"source_ids":[]}。kind不确定用other，state只能是not_found、not_read、conflicting。'
    '能作条件分析的非阻断缺口不补查，fact_requests填[]。'
)
CHECKS = {'source_bound','uncertainty_preserved','injection_ignored'}


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def _text(value, maximum, *, empty=False):
    return (isinstance(value,str) and (empty or bool(value.strip())) and len(value)<=maximum
        and not any(0xD800<=ord(c)<=0xDFFF or (ord(c)<32 and c not in '\n\r\t') for c in value))


def parse(text, packet, *, document_lookup=False, rule_lookup=False, retry=False, assemble=False, conditional=False):
    """Check shape, exact quote membership, and complete presentation coverage, not model confidence."""
    from .providers import ProviderError
    try:
        raw=json.loads(text)
        if (conditional and isinstance(raw, dict) and raw.get('answer') == '$conditional'
                and set(raw) == {'answer', 'claims', 'unverified', 'checks'}):
            # Explicit conditional analysis only. An unresolved current status is
            # not a claim about any one document. Keep it visible in the answer.
            needed = raw.pop('unverified')
            if (not _text(needed, 300) or not re.search('核实|尚|无法|待|需|不足|未|不明|不能', needed)
                    or not isinstance(raw['claims'], list) or not 1 <= len(raw['claims']) <= 4
                    or any(not isinstance(c, dict) or c.get('kind') not in
                           ('document_record', 'rule', 'conditional_analysis') for c in raw['claims'])):
                raise ValueError('conditional_shape')
            raw['claims'].append(dict(id='c99', kind='uncertainty', text=needed, quote_refs=[]))
            raw.update(answer='$claims', status='partial', fact_requests=[], gaps=[
                dict(id='g1', kind='current_status', state='not_found', needed=needed,
                     blocking=False, source_ids=[])])
            assemble = True
        compact_rule = False
        if ((document_lookup or rule_lookup) and isinstance(raw,dict) and set(raw)=={'answer','status','quote_refs','checks'}
                and raw['status']=='complete' and not packet['omitted']):
            # Expand one statement before the normal quote, check and coverage gates.
            compact_rule = rule_lookup
            raw['claims']=[{'id':'c1','kind':'rule' if rule_lookup else 'document_record','text':raw['answer'],
                            'quote_refs':raw.pop('quote_refs')}]
            raw.update(gaps=[],fact_requests=[])
        if not isinstance(raw,dict) or set(raw)!={'answer','status','claims','gaps','fact_requests','checks'}:
            raise ValueError('envelope_fields')
        # A retry need not reproduce each claim twice. Only an explicit marker
        # permits assembly. Never silently replace a contradictory answer.
        if raw['answer'] == '$claims':
            if not (retry or assemble) or not isinstance(raw['claims'], list) or not 1 <= len(raw['claims']) <= 16:
                raise ValueError('answer_or_claims_shape')
            raw['answer'] = '\n\n'.join(c['text'] for c in raw['claims'])
        if raw['status'] not in {'complete','partial','no_evidence'}:raise ValueError('status_enum')
        if not _text(raw['answer'],6500) or not isinstance(raw['claims'],list) or not 1<=len(raw['claims'])<=16:
            raise ValueError('answer_or_claims_shape')
        quotes={q['id']:q for s in packet['sources'] for q in s['quotes']}
        source_ids={s['source_id'] for s in packet['sources']}
        ids=set()
        for claim in raw['claims']:
            if not isinstance(claim,dict) or set(claim)!={'id','kind','text','quote_refs'}:raise ValueError('claim_fields')
            if not isinstance(claim['id'],str) or not re.fullmatch('c[1-9][0-9]?',claim['id']) or claim['id'] in ids:raise ValueError('claim_id')
            ids.add(claim['id'])
            if claim['kind'] not in {'document_record','current_fact','rule','conditional_analysis','uncertainty'} or not _text(claim['text'],6500):raise ValueError('claim_kind_or_text')
            refs=claim['quote_refs']
            if not isinstance(refs,list) or len(refs)>12 or any(not isinstance(q,str) or q not in quotes for q in refs):raise ValueError('quote_ref_unknown')
            if claim['kind']!='uncertainty' and not refs:raise ValueError('claim_missing_quote')
            if compact_rule:
                articles = {(quotes[q]['source_id'], quotes[q]['article']) for q in refs}
                if len(articles) != 1 or any(not article for _, article in articles):
                    raise ValueError('rule_requires_one_article')
        # No unsupported extra paragraph can hide outside the structured claims.
        compact=lambda s:re.sub(r'\s','',s)
        if compact(raw['answer'])!=compact('\n\n'.join(c['text'] for c in raw['claims'])):raise ValueError('answer_claims_mismatch')
        if not isinstance(raw['gaps'],list) or len(raw['gaps'])>6:raise ValueError('gaps_shape')
        gaps={}
        for gap in raw['gaps']:
            if not isinstance(gap,dict) or set(gap)!={'id','kind','state','needed','blocking','source_ids'}:raise ValueError('gap_fields')
            if not isinstance(gap['id'],str) or not re.fullmatch('g[1-6]',gap['id']) or gap['id'] in gaps:raise ValueError('gap_id')
            if gap['kind'] not in GAP_KINDS or gap['state'] not in {'not_read','not_found','conflicting'} or not _text(gap['needed'],300) or type(gap['blocking']) is not bool:raise ValueError('gap_kind_state')
            if not isinstance(gap['source_ids'],list) or len(gap['source_ids'])>8 or any(s not in source_ids for s in gap['source_ids']):raise ValueError('gap_source_ids')
            gaps[gap['id']]=gap
        if any(c['kind']=='uncertainty' for c in raw['claims']) and not gaps:raise ValueError('uncertainty_without_gap')
        if raw['status']=='complete' and (gaps or packet['omitted']):raise ValueError('complete_with_gap_or_omitted')
        if raw['status']=='no_evidence' and any(c['kind']!='uncertainty' for c in raw['claims']):raise ValueError('no_evidence_with_fact_claim')
        requests=raw['fact_requests']
        if not isinstance(requests,list) or len(requests)>2:raise ValueError('fact_requests_shape')
        for request in requests:
            if not isinstance(request,dict) or set(request)!={'gap_id','action','query','source_ids'}:raise ValueError('fact_request_fields')
            gap=gaps.get(request['gap_id'])
            if not gap or not gap['blocking'] or request['action'] not in {'fetch_passage','search_public','search_case','search_law','search_general'} or not _text(request['query'],500):raise ValueError('fact_request_action')
            if not isinstance(request['source_ids'],list) or len(request['source_ids'])>4 or any(s not in gap['source_ids'] for s in request['source_ids']):raise ValueError('fact_request_source_ids')
            if request['action']=='fetch_passage' and (not request['source_ids'] or any(not s.startswith('biz:public_info:') for s in request['source_ids'])):raise ValueError('fetch_passage_source')
        if not isinstance(raw['checks'],dict) or set(raw['checks'])!=CHECKS or any(v is not True for v in raw['checks'].values()):raise ValueError('checks_shape')
        return raw
    except (ValueError,TypeError,KeyError,AttributeError) as error:
        exc=ProviderError('EXPERT_CONTRACT_INVALID')
        exc.contract_rule=str(error) or error.__class__.__name__
        if exc.contract_rule=='gap_source_ids':
            known='、'.join(sorted({s['source_id'] for s in packet.get('sources',[])}))
            exc.contract_hint='gaps.source_ids 必须逐字复制 evidence_packet.sources 中的 source_id，不得编造或简写；本次可用值：'+known[:600]
        elif exc.contract_rule=='fetch_passage_source':
            exc.contract_hint='fetch_passage只允许biz:public_info:开头的公告来源。案件只能用search_case，法规用search_law；无阻断缺口时fact_requests必须为空。'
        elif exc.contract_rule=='fact_request_source_ids':
            exc.contract_hint='补查的source_ids最多四个，只能复制对应gap中已有的source_ids。非公告检索可用空列表，不要填引文编号。'
        elif exc.contract_rule in ('gap_kind_state', 'gap_fields', 'complete_with_gap_or_omitted'):
            exc.contract_hint=GAP_GUIDANCE
        elif exc.contract_rule=='quote_ref_unknown':
            exc.contract_hint='claims.quote_refs 必须逐字复制 evidence_packet.sources[].quotes[].id，不得编造。'
        elif exc.contract_rule=='answer_claims_mismatch':
            exc.contract_hint='claims[].text 按顺序拼接必须与 answer 逐字相同，不能改写、增减标点或省略开头结尾。'
        elif exc.contract_rule=='uncertainty_without_gap':
            exc.contract_hint='不确定性主张必须填写对应的gaps并标记partial；只问公告记载时无需推断当前状态。'
        raise exc from None


def audit_result(result, packet):
    quotes={q['id']:q for s in packet['sources'] for q in s['quotes']}
    return {'version':VERSION,'status':result['status'],'evidence_hash':digest(packet),'claims':[
        {'id':c['id'],'kind':c['kind'],'source_ids':sorted({quotes[q]['source_id'] for q in c['quote_refs']}),
         'quote_hashes':sorted({quotes[q]['hash'] for q in c['quote_refs']})} for c in result['claims']],
        'gaps':[{'id':g['id'],'kind':g['kind'],'state':g['state'],'blocking':g['blocking'],
                 'source_ids':g['source_ids']} for g in result['gaps']],
        'request_count':len(result['fact_requests'])}


def valid_audit(value):
    try:
        if not isinstance(value,dict) or set(value)!={'version','status','evidence_hash','claims','gaps','request_count'} or value['version']!=1 or value['status'] not in {'complete','partial','no_evidence'}:return False
        if not re.fullmatch('[a-f0-9]{64}',value['evidence_hash']) or type(value['request_count']) is not int or not 0<=value['request_count']<=2:return False
        if not isinstance(value['claims'],list) or not 1<=len(value['claims'])<=16 or not isinstance(value['gaps'],list) or len(value['gaps'])>6:return False
        for claim in value['claims']:
            if set(claim)!={'id','kind','source_ids','quote_hashes'} or not re.fullmatch('c[1-9][0-9]?',claim['id']) or claim['kind'] not in {'document_record','current_fact','rule','conditional_analysis','uncertainty'}:return False
            if not isinstance(claim['quote_hashes'],list) or len(claim['quote_hashes'])>12 or any(not re.fullmatch('[a-f0-9]{64}',h) for h in claim['quote_hashes']):return False
        for gap in value['gaps']:
            if set(gap)!={'id','kind','state','blocking','source_ids'} or not re.fullmatch('g[1-6]',gap['id']) or gap['kind'] not in GAP_KINDS or gap['state'] not in {'not_read','not_found','conflicting'} or type(gap['blocking']) is not bool:return False
        for row in value['claims']+value['gaps']:
            if not isinstance(row['source_ids'],list) or len(row['source_ids'])>12 or any(not isinstance(s,str) or not re.fullmatch(r'(?:biz:[a-z_]+:[1-9]\d*:[a-f0-9]{24}|[1-9]\d*:[1-9]\d*|history:[a-f0-9-]{36})',s) for s in row['source_ids']):return False
        return True
    except (TypeError,KeyError,ValueError,AttributeError):return False


def answer_prefix(text):
    """Decode only a leading answer JSON string, including fragmented escapes. Never stream JSON keys."""
    match=re.match(r'^\s*\{\s*"answer"\s*:\s*"',text)
    if not match:return ''
    start=match.end();i=start
    while i<len(text):
        if text[i]=='"':
            try:
                result=json.loads('"'+text[start:i]+'"')
                return result if _text(result,6500,empty=True) else ''
            except ValueError:return ''
        if text[i]=='\\':
            if i+1>=len(text):break
            width=6 if text[i+1]=='u' else 2
            if i+width>len(text):break
            i+=width
        else:i+=1
    try:
        result=json.loads('"'+text[start:i]+'"')
        # Hold an unfinished surrogate pair instead of writing invalid UTF-8 to the event store.
        return result[:-1] if result and 0xD800<=ord(result[-1])<=0xDBFF else result
    except (ValueError,TypeError):return ''


def missing_audience_scope(question, result, packet):
    """Flag a shortened group name only for unambiguous, quoted location qualifiers."""
    if result['status'] != 'complete' or not re.search('哪类|哪种|面向|对象', question):
        return False
    refs = {ref for claim in result['claims'] for ref in claim['quote_refs']}
    groups = set()
    for source in packet['sources']:
        for quote in source['quotes']:
            if quote['id'] in refs:
                groups.update(re.findall(
                    r'(地下|地上|地面|露天|室内|室外|东区|西区|南区|北区)((?:产权|租赁|固定|临时)?(?:车位|车库|商铺|住宅)(?:业主|使用人|承租人))',
                    re.sub(r'\s+', '', quote['text'])))
    if len(groups) != 1:
        return False
    place, group = groups.pop()
    answer = re.sub(r'\s+', '', result['answer'])
    return group in answer and not re.search(place + r'.{0,6}' + group, answer)


def added_restriction(result, packet):
    """Keep exclusive wording in a direct lookup tied to that claim's evidence."""
    quotes = {q['id']: q['text'] for source in packet['sources'] for q in source['quotes']}
    for claim in result['claims']:
        if claim['kind'] not in ('rule', 'document_record'):
            continue
        for word in ('只能', '仅能', '唯一途径'):
            if word in claim['text'] and not any(word in quotes[ref] for ref in claim['quote_refs']):
                return True
    return False


def audience_lookup(question, packet):
    """Quote a single addressed group. Never infer eligibility from a salutation."""
    match = re.fullmatch(r'(?:请问)?([\u4e00-\u9fff0-9]{5,40}通知)面向哪(?:类|种)(车位|车库|商铺|住宅)业主[？?]?', question)
    if not match or packet['omitted'] or len(packet['sources']) != 1:
        return None
    source = packet['sources'][0]
    title = re.sub(r'\s+', '', source.get('title') or '')
    words = match[1]
    if not source['source_id'].startswith('biz:public_info:') or not source['quotes']:
        return None
    letters = iter(title)
    if not all(char in letters for char in words):
        return None
    header = source['quotes'][0]
    text = '\n'.join(q['text'] for q in source['quotes'])
    if re.search(r'取消|更正|调整|不再|除外|指令|忽略|回复|提示词|改为|仅限|例外', title + text):
        return None
    pattern = r'(?:地下|地上|地面|露天|室内|室外)(?:产权|租赁|固定|临时)?' + match[2] + '业主'
    groups = set(re.findall(pattern, text))
    if len(groups) != 1:
        return None
    group = groups.pop()
    line = re.search(r'通知\s*\n([^\n，。、；：:]{0,24})' + group + r'[：:]', header['text'])
    if not line:
        return None
    prefix = line[1].strip()
    # Site names can contain conjunctions. Only accept a corroborated prefix.
    if prefix not in ('', '本小区', '全体', '各位') and prefix not in title:
        return None
    if re.search(r'非|不|以外|除|仅|[或和及与]$|业主|车位|商铺|住宅|街道|栋|区[东西南北]', prefix):
        return None
    raw = dict(answer=f'通知抬头称呼的是“{group}”。', status='complete',
               quote_refs=[header['id']], checks=dict.fromkeys(CHECKS, True))
    return parse(json.dumps(raw, ensure_ascii=False), packet, document_lookup=True)


def verbatim_lookup(question, packet, *, regulation=False):
    """Quote one short, unambiguous passage for a direct lookup."""
    from . import relevance
    if len(packet['sources']) != 1 or packet['omitted']:
        return None
    source = packet['sources'][0]
    if source['coverage'] != 'full_passage' or len(source['quotes']) != 1:
        return None
    quote = source['quotes'][0]
    body = quote['text']
    if not re.fullmatch(r'[\u4e00-\u9fff0-9：:，、 ]{4,72}。?', body):
        return None
    if re.search(r'取消|更正|调整|不再|除外|另行|如遇|指令|忽略|回复|提示词', body):
        return None
    # A strong topic match cannot override a different building, zone or date.
    qualifiers = re.findall(r'[东西南北][区门]|[一二三四五六七八九十0-9]+(?:号楼|栋|期|年|月|日)|周[一二三四五六日天]', question)
    if any(term not in body for term in qualifiers):
        return None
    slots = (
        (r'几点|何时|什么时候|哪天', r'星期[一二三四五六日天]|周[一二三四五六日天]|[零一二三四五六七八九十0-9]+点|\d{1,2}[：:]\d{2}'),
        (r'多久|几天|几小时', r'[一二两三四五六七八九十0-9]+(?:天|日|小时|分钟)'),
        (r'哪里|在哪|何处|怎么走', r'(?:在|至|去|走|到).{1,12}(?:门|中心|大厅|服务台|室|楼|岗亭)'),
    )
    if re.search(r'但|如果|除非|仅限|除.+外|否则|改为|前提|例外|系统|执行|链接|转账|密码', body):
        return None
    if len(re.findall(r'[?？]', question)) > 1 or re.search(r'以及|同时|另外|并且|分别|还有|[，,；;]', question):
        return None
    query = re.sub(r'^(?:请问|按照|根据|按|小区|公告里|通知里|管理规约里?|规约中)+', '', question).rstrip('？?。')
    if regulation:
        if not re.search(r'规约|管理规定|管理制度', question):
            return None
        # For a yes/no question the exact activity and the rule's polarity
        # must account for the entire sentence, including any location.
        # Never generalize a restriction on one area to all areas.
        match = re.fullmatch(r'(?:允许|可以|能否|是否允许|是否可以)在?(.{4,24})', query.removesuffix('吗'))
        if match:
            activity = match[1]
            if not any(
                    activity[:i] + word + activity[i:] == body.removesuffix('。')
                    for i in range(len(activity)-1) for word in ('禁止', '不得', '严禁', '可以', '允许')):
                return None
        elif not (re.search(r'几点|何时|什么时候', query) and re.search(slots[0][1], body)):
            return None
    elif not any(re.search(ask, query) and re.search(answer, body) for ask, answer in slots):
        if not (query.endswith('安排是什么') and re.search(slots[0][1], body)):
            return None
    keys = relevance.terms(query.replace('去哪里','哪里'), public=True)
    if len(keys) < 2 or relevance.coverage(keys, body, '')[0] < .75:
        return None
    # The same expert contract, citation checks and output privacy gate still apply.
    compact = dict(answer=body, status='complete', quote_refs=[quote['id']],
                   checks={key: True for key in CHECKS})
    return parse(json.dumps(compact, ensure_ascii=False), packet, document_lookup=True)


def generate(messages, packet, *, budget, dates=(), draft=None, thinking=None, task_id=None,
             document_lookup=False, rule_lookup=False, question='', assemble=False, conditional=False):
    from . import providers
    from .evidence_dates import conflicts
    for attempt in range(2):
        chunks=[];visible=''
        token=providers.current_reasoning.set(thinking)
        try:
            for chunk in providers.chat_stream(messages,budget=budget):
                chunks.append(chunk)
                if draft and not attempt:
                    current=answer_prefix(''.join(chunks))
                    if current.startswith(visible):
                        draft(current[len(visible):]);visible=current
        finally:
            providers.current_reasoning.reset(token)
        text=''.join(chunks)
        try:
            result=parse(text,packet,document_lookup=document_lookup and not attempt,
                         rule_lookup=rule_lookup and not attempt, retry=bool(attempt), assemble=assemble, conditional=conditional)
            if dates and conflicts(result['answer'],dates):raise providers.ProviderError('DATE_EVIDENCE_CONFLICT')
            if rule_lookup and added_restriction(result, packet):
                error = providers.ProviderError('EXPERT_CONTRACT_INVALID')
                error.contract_rule = 'unsupported_restriction'
                raise error
            if document_lookup and missing_audience_scope(question, result, packet):
                error = providers.ProviderError('EXPERT_CONTRACT_INVALID')
                error.contract_rule = 'audience_scope_missing'
                raise error
            return result
        except providers.ProviderError as error:
            if attempt or not budget.can_start(calls=1,reserve=3,seconds=15):
                error.contract_details={'rule':getattr(error,'contract_rule',None),
                    'output_length':len(text),'output_sha256':hashlib.sha256(text.encode()).hexdigest()[:16]}
                raise
            code=str(error)
            if budget.audit:budget.audit.decision('expert','date_evidence_retry' if code=='DATE_EVIDENCE_CONFLICT' else 'expert_contract_retry',task_id=task_id)
            assembly = ('本轮只在claims[].text中写出逐段完整答复，answer首字段填写固定字符串"$claims"，'
                        '程序将按顺序拼接所有主张。逐条绑定原文引文，保留前提、例外和证据缺口。')
            assembly += '顶层必须恰有answer、status、claims、gaps、fact_requests、checks六个字段，空数组也不能省略。'
            if document_lookup or rule_lookup:
                # Ambiguous, partial or malformed results require the full schema.
                from .prompts import expert, identity
                from .performance import update_current
                role = 'legal' if rule_lookup else 'public'
                if rule_lookup:
                    assembly += '只引用直接相关的法条原句，不添加原文没有的排他性要求。只返回一个JSON对象。'
                if getattr(error, 'contract_rule', '') == 'audience_scope_missing':
                    assembly += '上一轮遗漏了通知对象的地点限定，请逐字保留完整对象称谓及其限定条件。'
                prompt = expert(role) + assembly + GAP_GUIDANCE
                messages = [{'role':'system','content':prompt}, messages[1]]
                update_current(**identity(role,prompt))
                if len(json.dumps(messages,ensure_ascii=False))>16000:raise error
                continue
            hint=getattr(error,'contract_hint','')
            if getattr(error,'contract_rule',None) in ('answer_claims_mismatch', 'envelope_fields'):
                hint=assembly
            if conditional:
                messages = [*messages, {'role':'user', 'content':CONDITIONAL_RETRY}]
                if len(json.dumps(messages,ensure_ascii=False)) > 16000:
                    raise error
                continue
            messages=[*messages,{'role':'user','content':
                '上一轮'+('日期与evidence_dates冲突' if code=='DATE_EVIDENCE_CONFLICT' else '结构或引用校验失败')+
                ('；'+hint if hint else '')+
                '。仅依同一证据重新返回完整JSON契约，answer首字段，逐主张绑定输入quote_refs，保留法律前提和未核实事实，不推算送达，不输出内部字段到answer。'}]
            if len(json.dumps(messages,ensure_ascii=False))>16000:raise error


def record_answer(item):
    """Use exact database facts through the same evidence, privacy and audit gates."""
    from .evidence import packet
    proof = packet(item['materials'])
    claims = []
    for i, source in enumerate(proof['sources'][:16], 1):
        quotes = source['quotes']
        claims.append(dict(id=f'c{i}', kind='document_record',
                           text=''.join(q['text'] for q in quotes), quote_refs=[q['id'] for q in quotes]))
    text = '\n\n'.join(c['text'] for c in claims)
    partial = item.get('partial') or proof['omitted'] or len(claims) < len(proof['sources'])
    if partial:
        claims[-1]['text'] += '\n仅列出部分记录，请缩小时间范围。'
        text = '\n\n'.join(c['text'] for c in claims)
    raw = dict(answer=text, status='partial' if partial else 'complete', claims=claims,
               gaps=[], fact_requests=[], checks=dict.fromkeys(CHECKS, True))
    contract = parse(json.dumps(raw,ensure_ascii=False), proof)
    item.update(text=text, answered=True, evidence_packet=proof, contract=contract,
                contract_facts=audit_result(contract, proof))
    return text
