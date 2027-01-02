"""Attributable excerpts shared by generation and review, with explicit coverage."""
import json
import re
from .expert_contract import digest
from . import relevance


def quotes(material, *, query=''):
    text=material.get('text','')
    if not isinstance(text,str):return []
    sid=material['source_id'];article=material.get('article')
    # Never clip a retrieved law article and silently drop its exceptions.
    if material.get('kind', '').startswith('finance_') or material.get('kind') == 'my_claims':
        parts = [text[i:i+2400] for i in range(0, len(text), 2400)]
    elif article:
        parts=[text] if len(text)<=2400 else []
    else:
        parts=[text[:320], *material.get('matched_passages', ())]
        pattern='|'.join(re.escape(term) for term in dict.fromkeys(
            [q for q in re.split(r'\s+',query) if 1<len(q)<30]+['责令于','期限','送达','生效','届满','交接','退出','履行','裁判主文']))
        # Scan iteratively: a long OCR must not allocate a list of every matching word.
        targets=[term for term in ('送达','回证','签收','期限','截止','届满','责令于','生效','解除','终止','裁判主文','退场','退出','交接','移交','履行') if term in query]
        # A natural-language question rarely occurs verbatim in a long post.
        # Keep the header and add the most relevant later window with its original text.
        if len(text) > 320 and not targets and len(parts) < 3:
            keys = relevance.terms(query, public=material.get('kind') == 'public_info')
            if keys:
                def score(offset):
                    return relevance.coverage(keys, text[offset:offset+320], '')[0]
                offset = max(range(0, len(text), 240), key=score)
                # The introduction can repeat the title and outrank the answer
                # immediately below it. Include that continuation in this case.
                offset = offset or 240
                parts.append(text[offset:offset+320])
        for expression in (*targets,r'责令于|期限|送达|生效|届满|裁判主文',pattern):
            if len(parts)>=3:break
            for match in re.finditer(expression,text):
                excerpt=text[max(0,match.start()-80):match.end()+200]
                if excerpt and excerpt not in parts:parts.append(excerpt)
                if len(parts)>=3:break
        if material.get('date_evidence'):
            for name in ('signature','delivery'):
                parts.extend(c['quote'] for c in material['date_evidence'][name]['candidates'])
    result=[]
    for part in dict.fromkeys(p for p in parts if p):
        anchor={'source_id':sid,'locator':material.get('locator'),'article':article,'text':part}
        result.append({'id':'q'+digest(anchor)[:16],**anchor,'hash':digest(part)})
    return result


def prepare(material, *, query=''):
    return {**material,'evidence_quotes':quotes(material,query=query)}


def legal_materials(materials, dependencies):
    """Round-robin domains before packet's size bound, preserving rank within each."""
    from itertools import zip_longest
    groups = {'LAW': list(materials)}
    for task in dependencies:
        for material in task.get('materials', ()):
            groups.setdefault(material.get('kind'), []).append(material)
    return [m for row in zip_longest(*groups.values()) for m in row if m is not None]


def packet(materials, dependencies=(), *, maximum=12000):
    rows={}
    for material in [m for item in dependencies for m in item.get('materials',[])]+list(materials):
        key=(material['source_id'],material.get('locator'),material.get('article'))
        anchors=material.get('evidence_quotes') or quotes(material)
        if not anchors:
            if material.get('text','').strip():
                from .providers import ProviderError
                raise ProviderError('EVIDENCE_MESSAGE_BUDGET')
            continue
        row=rows.setdefault(key,{'source_id':key[0],'locator':key[1],'article':key[2],
            'title':material.get('title'),'source_date':str(material.get('source_date') or '') or None,'coverage':'excerpt','quotes':[]})
        known={q['id'] for q in row['quotes']}
        row['quotes'].extend(q for q in anchors if q['id'] not in known)
        if len(anchors)==1 and anchors[0]['text']==material.get('text'):row['coverage']='full_passage'
    output={'version':1,'sources':list(rows.values()),'omitted':[]}
    while len(json.dumps(output,ensure_ascii=False))>maximum and len(output['sources'])>1:
        removed=output['sources'].pop()
        output['omitted'].append({'source_id':removed['source_id'],'article':removed['article']})
    if len(json.dumps(output,ensure_ascii=False))>maximum:
        from .providers import ProviderError
        raise ProviderError('EVIDENCE_MESSAGE_BUDGET')
    return output


def model_packet(proof):
    """Request-local handles only. Keep hashes, locators and full IDs on the server."""
    sources, handles = [], {}
    for source in proof['sources']:
        quotes_view = []
        for quote in source['quotes']:
            key = f'q{len(handles)+1}'
            handles[key] = quote['id']
            quotes_view.append({'id': key, 'text': quote['text']})
        sources.append({**{k: source[k] for k in ('source_id', 'article', 'coverage', 'title', 'source_date')},
                        'quotes': quotes_view})
    return {**proof, 'sources': sources}, handles


def review_meta(source):
    """Source metadata the reviewer needs: quotes exclude title and publication date."""
    from .evidence_dates import publication_date
    title=source.get('title')
    return {'source_id':source['source_id'],'title':str(title)[:120] if title else None,
            'source_date':publication_date(source.get('source_date')) or
                (str(source['source_date']) if source.get('source_date') else None)}


def review_packet(items, *, trusted_dates=()):
    """Use exactly the quotes actually supplied to each expert; omit no referenced claim evidence."""
    claims=[];rows={};statuses=[];sources={}
    for item in items:
        if item.get('superseded_by'):continue
        result=item.get('contract')
        if not result:
            statuses.append({'expert':item['expert'].id,'status':item.get('status','NO_EVIDENCE')})
            continue
        available={q['id']:q for s in item['evidence_packet']['sources'] for q in s['quotes']}
        for claim in result['claims']:
            claims.append({**claim,'expert':item['expert'].id})
            for ref in claim['quote_refs']:rows[ref]=available[ref]
        # Gap claims also need their original coverage, not an assertion that the whole source is absent.
        for gap in result['gaps']:
            for source in item['evidence_packet']['sources']:
                if source['source_id'] in gap['source_ids']:
                    for quote in source['quotes']:rows[quote['id']]=quote
        for source in item['evidence_packet']['sources']:
            sources.setdefault(source['source_id'],review_meta(source))
        statuses.append({'expert':item['expert'].id,'status':item.get('status','COMPLETE'),
                         'gaps':result['gaps'],'coverage':[
                             {'source_id':s['source_id'],'coverage':s['coverage']} for s in item['evidence_packet']['sources']]})
    # Every cited source must survive the bound so quotes stay attributable.
    cited={quote['source_id'] for quote in rows.values()}
    others=[row for row in sources.values() if row['source_id'] not in cited]
    others.sort(key=lambda row: str(row.get('source_date') or ''), reverse=True)
    ordered=[row for row in sources.values() if row['source_id'] in cited]+others[:32]
    return {'version':2,'claims':claims,'quotes':list(rows.values()),'tasks':statuses,
            'evidence_dates':list(trusted_dates),'sources':ordered}


def fetch_passages(user, refs, query, budget):
    """Read only source-validated public posts; no model-supplied path, SQL or new ACL grant."""
    from .skills import validate_sources
    from .public_evidence import media_map,snapshot,version
    from apps.content.models import ContentPost
    from .performance import audited
    @audited('fetch_passages',kind='query',actor='public')
    def read():
        validate_sources(user,list(refs))
        cache=budget.evidence_passages
        rows=[]
        for source in refs:
            if source['kind']!='public_info' or not source['source_id'].startswith('biz:public_info:'):
                raise ValueError('DELEGATION_DENIED')
            key=source['source_id']
            if key not in cache:
                post=ContentPost.objects.get(pk=int(source['locator']))
                media=media_map([post]);row=snapshot(post,media)
                bound_body = 'body_hash' in row and key.endswith(':'+version(row))
                if 'body_hash' in row and not bound_body:
                    # An old reference cannot authorize fetching previously unbound text.
                    row.pop('body_hash')
                if not key.endswith(':'+version(row)):
                    # recent/history 列表生成的是旧版 business_version，与新版快照版本算法不同。
                    from apps.content.posts import PostService
                    from .skills import business_version
                    legacy={'id':post.pk,'title':post.title,'text':PostService.summary(post,2000),'source_date':str(post.published_at)}
                    if not key.endswith(':'+business_version(legacy,'public_info')):
                        raise ValueError('SOURCE_REVOKED')
                # Read full OCR only after validating the exact original image/text identities.
                from .public_evidence import _body
                text=_body(post) if bound_body else row['text'].split('\n图片文字',1)[0]
                if len(text)>100000:
                    from .providers import ProviderError
                    raise ProviderError('EVIDENCE_MESSAGE_BUDGET')
                for image in row.get('images',[]):
                    additional=media[image['media_id']].text.text.strip()
                    if len(text)+len(additional)>100000:
                        from .providers import ProviderError
                        raise ProviderError('EVIDENCE_MESSAGE_BUDGET')
                    text+='\n'+additional
                cache[key]={**row,'text':text}
            rows.append({**cache[key],'passage_quotes':quotes({**source,'text':cache[key]['text']},query=query)})
        validate_sources(user,list(refs))
        return rows
    return read()


def valid_review_packet(value):
    try:
        if not isinstance(value,dict) or set(value)!={'version','claims','quotes','tasks','evidence_dates','sources'} or value['version']!=2:return False
        if any(not isinstance(value[k],list) for k in ('claims','quotes','tasks','evidence_dates','sources')):return False
        if len(value['claims'])>128 or len(value['quotes'])>128 or len(value['tasks'])>8 or len(value['sources'])>160:return False
        source_ids=set()
        for source in value['sources']:
            if set(source)!={'source_id','title','source_date'} or not isinstance(source['source_id'],str) or not 0<len(source['source_id'])<=160:return False
            if source['title'] is not None and (not isinstance(source['title'],str) or len(source['title'])>120):return False
            if source['source_date'] is not None and (not isinstance(source['source_date'],str) or not 0<len(source['source_date'])<=64):return False
            source_ids.add(source['source_id'])
        ids=set()
        for quote in value['quotes']:
            if set(quote)!={'id','source_id','locator','article','text','hash'} or not isinstance(quote['text'],str) or len(quote['text'])>2400 or quote['hash']!=digest(quote['text']):return False
            if not re.fullmatch('q[a-f0-9]{16}',quote['id']) or quote['source_id'] not in source_ids:return False
            anchor={k:quote[k] for k in ('source_id','locator','article','text')}
            if quote['id']!='q'+digest(anchor)[:16]:return False
            ids.add(quote['id'])
        for claim in value['claims']:
            if set(claim)!={'id','kind','text','quote_refs','expert'} or any(q not in ids for q in claim['quote_refs']):return False
        return True
    except (ValueError,TypeError,KeyError,AttributeError):return False


def independent_records(candidate, packet):
    """Only verbatim, standalone records can be regrouped without losing qualifications."""
    if (not valid_review_packet(packet) or packet['evidence_dates']
            or any(t.get('gaps') or t.get('status') != 'COMPLETE' for t in packet['tasks'])):
        return []
    claims = packet['claims']
    if len(claims) < 2 or any(c['kind'] not in ('document_record', 'current_fact', 'rule')
                             or not c['quote_refs'] for c in claims):
        return []
    if any(re.search(r'但|例外|除外|除非|除.+外|前提|仅限|若|如果|否则|上述|前述|其中|该项|后者|前者|另有规定|不适用', c['text'])
           for c in claims):
        return []
    # Exclude fused prose, notices, date/period prefixes and conditional analyses.
    if re.sub(r'\s', '', candidate) != re.sub(r'\s', '', ''.join(c['text'] for c in claims)):
        return []
    return claims


def independent_date_record(candidate, proof, paragraph):
    """Only the pre-existing, server-rendered date block can survive here.

    Discard all model prose. Never keep an implicated date, a date without
    its source, or ambiguous anchors. The caller revalidates and re-reviews.
    """
    from .evidence_dates import render
    if (type(paragraph) is not int or not valid_review_packet(proof)
            or not 0 < paragraph < len(candidate.split('\n\n'))
            or len(proof['evidence_dates']) != 1):
        return []
    fact = proof['evidence_dates'][0]
    if not isinstance(fact, dict) or not {'signature', 'delivery', 'publication', 'source_id'} <= fact.keys():
        return []
    if (fact['signature']['status'] != 'observed' or fact['delivery']['status'] == 'conflict'
            or not fact['signature']['candidates']):
        return []
    header = render([fact])
    if header != candidate.split('\n\n')[0]:
        return []
    refs = [q['id'] for q in proof['quotes'] if q['source_id'] == fact['source_id']]
    if not refs:
        return []
    return [dict(id='c1', kind='document_record', expert='public', text=header, quote_refs=refs)]


def retained_documents(candidate, proof, paragraph):
    """Salvage standalone document extracts only after a located analysis refusal.

    An unverified date preamble, synthesis, failed input, blocking gap or qualification
    spanning sections makes extraction unsafe. Never treat claims as reviewed.
    """
    if type(paragraph) is not int or not valid_review_packet(proof):
        return []
    prefix = []
    if proof['evidence_dates']:
        prefix = independent_date_record(candidate, proof, paragraph)
        if not prefix:
            return []
        candidate = candidate.split('\n\n', 1)[1]
        paragraph -= 1
    claims = proof['claims']
    if (not 0 <= paragraph < len(claims)
            or claims[paragraph]['kind'] not in ('rule', 'conditional_analysis')
            or candidate.split('\n\n') != [c['text'] for c in claims]):
        return []
    if any(t.get('status') != 'COMPLETE' or any(
            g.get('kind') != 'current_status' or g.get('blocking') is not False
            or g.get('state') != 'not_found' for g in t.get('gaps', [])) for t in proof['tasks']):
        return []
    # Keep only a leading block of independent records, never a conclusion,
    # an isolated rule or a fragment following the rejected analysis.
    kept = []
    for claim in claims:
        if claim['kind'] != 'document_record':
            break
        if (not claim['quote_refs'] or re.search(
                r'但|例外|除外|除非|除.+外|前提|仅限|若|如果|否则|上述|前述|其中|该项|后者|前者|另有规定|不适用|因此|据此',
                claim['text'])):
            return []
        kept.append(claim)
    if any(c['kind'] in ('current_fact', 'document_record') for c in claims[len(kept):]):
        return []
    if prefix:
        prefix[0]['id'] = 'c0'
    return prefix + kept if kept else []


def record_packet(packet, claims):
    """Keep entire quotes (including exceptions) and the original coverage metadata."""
    refs = {ref for claim in claims for ref in claim['quote_refs']}
    quotes = [q for q in packet['quotes'] if q['id'] in refs]
    source_ids = {q['source_id'] for q in quotes}
    return {**packet, 'claims': claims, 'quotes': quotes,
            'sources': [s for s in packet['sources'] if s['source_id'] in source_ids]}
