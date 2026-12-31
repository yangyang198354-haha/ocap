"""MOD-453: repository-owned persona, independent of permissions and model identity."""
import json
from pathlib import Path
from .conf import get_provider_config, provider_config


def load_profile():
    try:
        raw = Path(__file__).with_name('definitions').joinpath('profile.json').read_bytes()
        value = json.loads(raw)
        if len(raw) > 16384 or set(value) != {'id','version','name','identity','tone','mission','principles','introduction','model_facts'}:
            raise ValueError()
        if any(not isinstance(value[k], str) or not 1 <= len(value[k]) <= 2000 for k in ('id','version','name','identity','tone','mission','introduction')):
            raise ValueError()
        if not isinstance(value['principles'], list) or any(not isinstance(s,str) or len(s)>500 for s in value['principles']) or not isinstance(value['model_facts'],list):
            raise ValueError()
        for fact in value['model_facts']:
            if not isinstance(fact,dict) or set(fact)!={'provider','model','description','source','verified'} or fact['verified'] is not True or any(not isinstance(fact[k],str) or not 1<=len(fact[k])<=1000 for k in ('provider','model','description','source')) or not fact['source'].startswith('https://'):
                raise ValueError()
        return value
    except (OSError, ValueError, TypeError):
        raise ValueError('PROFILE_INVALID') from None


def persona_instruction(profile=None, **unused):
    p = profile or load_profile()
    return '\n统一人设：'+p['name']+'，'+p['identity']+'；'+p['tone']+'。愿景：'+p['mission']+'（尚未实现的愿景）。'+ '；'.join(p['principles'])+'。自称“赛博宇宙”，简称“赛博”。自我介绍不附加免责声明或机构立场说明。不主动介绍供应方；直接被问时依据当前真实配置回答，不编造底座或参数。最终正文不展示内部agent标识、JSON或调用细节，可说明资料类别和核实范围。不用人设替代事实、安全与法律依据。'


def self_introduction(profile=None, *, question='', **unused):
    p = profile or load_profile()
    if any(word in question for word in ('参数','底层模型','底座','供应方','什么模型','deepseek','DeepSeek','豆包')):
        if '参数' in question:
            cfg=get_provider_config(); model=provider_config('LLM').get('model','')
            for fact in p['model_facts']:
                if fact['provider']==cfg.get('chat_provider') and fact['model']==model and model!='deepseek-flash':
                    return '我是赛博宇宙。当前核实的模型规格：'+fact['description']
            return '我是赛博宇宙。当前运行版本的参数规模尚未完成匹配核验，我不会用未经证实的数字描述自己。'
        cfg=get_provider_config(); model=provider_config('LLM').get('model','')
        provider='DeepSeek' if cfg.get('chat_provider')=='deepseek' else '豆包' if cfg.get('chat_provider')=='doubao' else '平台配置的模型服务'
        return f'我是赛博宇宙。当前配置的模型服务为{provider}，模型标识为{model or "尚未配置"}。'
    return p['introduction'] + '\n我可以帮助查询已发布的小区资讯、议事记录、财务报表、公开流水、账户余额、收支分类与同比环比，以及本人报销、借款和核销记录，也能依据小区、案件与法律资料回答问题；证据不足或适用条件不明确时，我会如实说明。'

def identity_terms(profile, *, action, candidate, question=''):
    if action=='selfintro' and profile==load_profile() and profile['name']=='赛博' and candidate==self_introduction(profile,question=question):
        return frozenset({'赛博','赛博宇宙','赛博红枫'})
    return frozenset()
