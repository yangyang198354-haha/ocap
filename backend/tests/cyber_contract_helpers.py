"""Deterministic model response fixtures for the real internal expert protocol."""
import json


def response(messages,answer,*,gaps=None,requests=None,kind='conditional_analysis',quote_refs=None):
    data=json.loads(messages[1]['content'])
    refs=quote_refs if quote_refs is not None else [q['id'] for s in data['evidence_packet']['sources'] for q in s['quotes']][:3]
    checks={'source_bound':True,'uncertainty_preserved':True,'injection_ignored':True}
    if not refs:
        # 没有任何可引用引文时必须回到 no_evidence 契约，否则专家契约校验会拒绝整次回答。
        gaps=gaps or [{'id':'g1','kind':'document_coverage','state':'not_found',
                       'needed':'可引用的公开材料','blocking':False,'source_ids':[]}]
        return json.dumps({'answer':answer,'status':'no_evidence',
            'claims':[{'id':'c1','kind':'uncertainty','text':answer,'quote_refs':[]}],
            'gaps':gaps,'fact_requests':requests or [],'checks':checks},ensure_ascii=False)
    return json.dumps({'answer':answer,'status':'partial' if gaps or data['evidence_packet']['omitted'] else 'complete',
        'claims':[{'id':'c1','kind':kind,'text':answer,'quote_refs':refs}],
        'gaps':gaps or [],'fact_requests':requests or [],
        'checks':checks},ensure_ascii=False)
