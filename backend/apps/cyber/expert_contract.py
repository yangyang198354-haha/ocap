"""Closed internal expert results; only their checked answer reaches the user stream."""
import hashlib
import json
import re

VERSION = 1
GAP_KINDS = {'current_status','handover','service_exit','delivery','deadline','contract_status',
             'contradiction','document_coverage','rule_validity','other'}
CHECKS = {'source_bound','uncertainty_preserved','injection_ignored'}


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def _text(value, maximum, *, empty=False):
    return (isinstance(value,str) and (empty or bool(value.strip())) and len(value)<=maximum
        and not any(0xD800<=ord(c)<=0xDFFF or (ord(c)<32 and c not in '\n\r\t') for c in value))


def parse(text, packet):
    """Check shape, exact quote membership, and complete presentation coverage, not model confidence."""
    from .providers import ProviderError
    try:
        raw=json.loads(text)
        if not isinstance(raw,dict) or set(raw)!={'answer','status','claims','gaps','fact_requests','checks'}:
            raise ValueError('envelope_fields')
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
        elif exc.contract_rule=='quote_ref_unknown':
            exc.contract_hint='claims.quote_refs 必须逐字复制 evidence_packet.sources[].quotes[].id，不得编造。'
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


def generate(messages, packet, *, budget, dates=(), draft=None, thinking=None, task_id=None):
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
            result=parse(text,packet)
            if dates and conflicts(result['answer'],dates):raise providers.ProviderError('DATE_EVIDENCE_CONFLICT')
            return result
        except providers.ProviderError as error:
            if attempt or not budget.can_start(calls=1,reserve=3,seconds=15):
                error.contract_details={'rule':getattr(error,'contract_rule',None),
                    'output_length':len(text),'output_sha256':hashlib.sha256(text.encode()).hexdigest()[:16]}
                raise
            code=str(error)
            if budget.audit:budget.audit.decision('expert','date_evidence_retry' if code=='DATE_EVIDENCE_CONFLICT' else 'expert_contract_retry',task_id=task_id)
            hint=getattr(error,'contract_hint','')
            messages=[*messages,{'role':'user','content':
                '上一轮'+('日期与evidence_dates冲突' if code=='DATE_EVIDENCE_CONFLICT' else '结构或引用校验失败')+
                ('；'+hint if hint else '')+
                '。仅依同一证据重新返回完整JSON契约，answer首字段，逐主张绑定输入quote_refs，保留法律前提和未核实事实，不推算送达，不输出内部字段到answer。'}]
            if len(json.dumps(messages,ensure_ascii=False))>16000:raise error
