"""Deterministic model response fixtures for the real internal expert protocol."""
import json


def response(messages,answer,*,gaps=None,requests=None,kind='conditional_analysis',quote_refs=None):
    data=json.loads(messages[1]['content'])
    refs=quote_refs if quote_refs is not None else [q['id'] for s in data['evidence_packet']['sources'] for q in s['quotes']][:3]
    return json.dumps({'answer':answer,'status':'partial' if gaps or data['evidence_packet']['omitted'] else 'complete',
        'claims':[{'id':'c1','kind':kind,'text':answer,'quote_refs':refs}],
        'gaps':gaps or [],'fact_requests':requests or [],
        'checks':{'source_bound':True,'uncertainty_preserved':True,'injection_ignored':True}},ensure_ascii=False)
