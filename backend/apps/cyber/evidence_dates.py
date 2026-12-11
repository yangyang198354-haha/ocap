"""Source-bound OCR date roles, kept outside lossy prose compaction."""
import hashlib
import re
from datetime import date,datetime
from zoneinfo import ZoneInfo

NUMBER=r'[0-9〇零一二三四五六七八九十]{1,4}'
DATE=rf'(?P<year>[12][0-9]{{3}}|[二一][〇零一二三四五六七八九]{{3}})\s*(?:年|[-/.])\s*(?P<month>{NUMBER})\s*(?:月|[-/.])\s*(?P<day>{NUMBER})\s*日?'
DATE_RE=re.compile(DATE)
ORDER='责令限期退出物业服务区域决定书'


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def number(value):
    if value.isascii() and value.isdigit():return int(value)
    digits={word:index for index,word in enumerate('零一二三四五六七八九')};digits['〇']=0
    if '十' in value:
        left,right=value.split('十')
        return (digits[left] if left else 1)*10+(digits[right] if right else 0)
    return int(''.join(str(digits[word]) for word in value))


def iso(match):
    try:return date(*(number(match[key]) for key in ('year','month','day'))).isoformat()
    except (ValueError,KeyError):return None


def publication_date(value):
    """Program-supplied publication timestamp as a Beijing calendar date."""
    if not value:return None
    try:published=datetime.fromisoformat(str(value))
    except (TypeError,ValueError):return None
    if published.tzinfo is None:published=published.replace(tzinfo=ZoneInfo('Asia/Shanghai'))
    return published.astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat()


def role(candidates):
    values=sorted({item['date'] for item in candidates})
    return {'status':'observed' if len(values)==1 else 'conflict' if values else 'not_observed',
            'date':values[0] if len(values)==1 else None,'candidates':candidates[:8]}


def extract(row, media):
    signatures,deliveries=[],[]
    relevant=False
    for image in row.get('images',[]):
        item=media[image['media_id']]
        text=item.text.text.strip()  # Full hash-verified OCR, including beyond the prose limit.
        lines=list(re.finditer(r'[^\r\n]+',text))
        header=''.join(re.sub(r'\s','',m[0]) for m in lines[:6])
        is_order=ORDER in header
        relevant|=is_order
        before=len(signatures)
        for index,line in enumerate(lines):
            match=DATE_RE.fullmatch(line[0].strip())
            if not (is_order and match and index and iso(match)):continue
            previous=lines[index-1][0].strip()
            # A standalone date after the issuer is a signature; body dates are not.
            if not re.fullmatch(r'[\u4e00-\u9fff]{4,60}(?:局|政府|委员会|办公室)',previous):continue
            quote=previous+'\n'+line[0].strip()
            signatures.append({'date':iso(match),'media_id':image['media_id'],'text_hash':image['text_hash'],
                'quote':quote,'quote_hash':sha(quote),'offset':line.start()})
        if is_order and len(signatures)==before:
            for match in re.finditer(rf'(?:决定书)?落款(?:日期|时间)?\s*(?:为|是|[:：])?\s*(?:{DATE})',text):
                if iso(match) and not re.search(r'未|若|假设|例如',text[max(0,match.start()-6):match.start()]):
                    signatures.append({'date':iso(match),'media_id':image['media_id'],'text_hash':image['text_hash'],
                        'quote':match[0],'quote_hash':sha(match[0]),'offset':match.start()})
        if is_order or ORDER in text:
            deliveries.extend(delivery_candidates(text,image['media_id'],image['text_hash']))
    # Explicit service statements in the current bounded body are also evidence.
    body=row['text'].split('\n图片文字',1)[0]
    if relevant or ORDER in row.get('title','') or ORDER in body:
        deliveries.extend(delivery_candidates(body,None,sha(body)))
    if not relevant and not deliveries:return None
    published=datetime.fromisoformat(row['source_date'])
    if published.tzinfo is None:published=published.replace(tzinfo=ZoneInfo('Asia/Shanghai'))
    return {'version':1,'post_id':row['id'],'document_title':ORDER if relevant else row['title'],
        'publication':{'date':published.astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat(),
            'timestamp':row['source_date'],'timezone':'Asia/Shanghai'},
        'signature':role(signatures),'delivery':role(deliveries)}


def delivery_candidates(text,media_id,text_hash):
    output=[]
    patterns=[rf'送达日期\s*[:：为是]?\s*(?:{DATE})',rf'于\s*(?:{DATE})\s*(?:依法)?送达']
    for pattern in patterns:
        for match in re.finditer(pattern,text):
            prefix=re.split(r'[。；，\n]',text[max(0,match.start()-12):match.start()])[-1]
            if not iso(match) or re.search(r'未|拟|计划|预计|应|须|若|假设|例如|可能',prefix):continue
            if re.search(r'待核实|待确认|未核实',text[match.end():match.end()+12]):continue
            quote=match[0]
            output.append({'date':iso(match),'media_id':media_id,'text_hash':text_hash,
                'quote':quote,'quote_hash':sha(quote),'offset':match.start()})
    return output


def collect(materials,sources):
    allowed={source['source_id'] for source in sources}
    return [{**m['date_evidence'],'source_id':m['source_id']} for m in materials
            if m.get('date_evidence') and m['source_id'] in allowed]


def merge(*groups):
    return list({item['source_id']:item for group in groups for item in group}.values())


def model_facts(facts):
    # Models need the source/quote/date, not repeated cryptographic metadata.
    return [{**fact,**{name:{**fact[name],'candidates':[
        {key:item[key] for key in ('date','media_id','quote')} for item in fact[name]['candidates']]}
        for name in ('signature','delivery')}} for fact in facts]


def audit_facts(facts):
    rows=[]
    for fact in facts:
        for name in ('publication','signature','delivery'):
            value=fact[name]
            candidates=value.get('candidates',[])
            rows.append({'post_id':fact['post_id'],'source_id':fact['source_id'],'role':name,
                'status':value.get('status','observed'),'date':value['date'],
                'media_ids':sorted({c['media_id'] for c in candidates if c['media_id']}),
                'quote_hashes':sorted({c['quote_hash'] for c in candidates})})
    return rows


def valid_audit_facts(rows):
    from uuid import UUID
    try:
        if not isinstance(rows,list) or len(rows)>60:return False
        for row in rows:
            if set(row)!={'post_id','source_id','role','status','date','media_ids','quote_hashes'}:return False
            if type(row['post_id']) is not int or row['post_id']<=0 or not re.fullmatch(r'biz:public_info:\d+:[a-f0-9]{24}',row['source_id']):return False
            if row['source_id'].split(':')[2]!=str(row['post_id']):return False
            if row['role'] not in ('publication','signature','delivery') or row['status'] not in ('observed','not_observed','conflict'):return False
            if (row['date'] is not None)!=(row['status']=='observed'):return False
            if row['date'] is not None and date.fromisoformat(row['date']).isoformat()!=row['date']:return False
            if len(row['media_ids'])>8 or any(str(UUID(v))!=v for v in row['media_ids']):return False
            if len(row['quote_hashes'])>8 or any(not re.fullmatch('[a-f0-9]{64}',v) for v in row['quote_hashes']):return False
        return True
    except (ValueError,TypeError,KeyError,AttributeError):return False


def render(facts):
    lines=[]
    for fact in facts:
        def display(name):
            item=fact[name]
            return item['date'] if item['status']=='observed' else 'OCR日期冲突，需核对图片' if item['status']=='conflict' else '这份材料未见明确日期，不能确认'
        lines.append(f"《{fact['document_title']}》日期核对（公告#{fact['post_id']}）：公告发布日期 {fact['publication']['date']}（北京时间）；"
            f"决定落款日期 {display('signature')}；送达日期 {display('delivery')}。公告发布、决定落款与送达是不同事实；OCR所见日期不证明已经送达或决定已经生效。")
    return '\n'.join(lines)


def conflicts(text,facts):
    """Narrow role-labelled checks; do not compare unrelated dates in legal citations."""
    if not facts:return False
    signatures={fact['signature']['date'] for fact in facts if fact['signature']['status']=='observed'}
    all_signed=all(fact['signature']['status']=='observed' for fact in facts)
    if signatures:
        for sentence in re.split(r'[。；\n]',text):
            if '行政复议决定书' in sentence and '责令' not in sentence:continue
            if all_signed and re.search(r'(?:未提供|未见|缺少|未显示)[^，,。；\n但而]{0,80}(?:决定书)?落款',sentence):return True
            if all_signed and re.search(r'(?:决定书)?落款(?:日期|时间)?\s*(?:尚|仍|均)?(?:未提供|不明|不详|未核实|未完整核实)',sentence):return True
            for match in re.finditer(rf'(?:决定书)?落款(?:日期|时间)?\s*(?:为|是|[:：])?\s*(?:{DATE})',sentence):
                if iso(match) not in signatures:return True
    elif re.search(rf'(?:决定书)?落款(?:日期|时间)?\s*(?:为|是|[:：])?\s*(?:{DATE})',text):
        return True
    publications={fact['publication']['date'] for fact in facts}
    for match in re.finditer(rf'公告发布(?:日期|时间)?\s*(?:为|是|[:：])?\s*(?:{DATE})',text):
        if iso(match) not in publications:return True
    explicit_service=delivery_candidates(text,None,'')
    known={item['date'] for fact in facts for item in fact['delivery']['candidates']}
    return any(item['date'] not in known for item in explicit_service)
