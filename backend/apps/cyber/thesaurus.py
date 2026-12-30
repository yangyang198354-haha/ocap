"""MOD-441: unified keyword->expert thesaurus for cyber routing and retrieval.

Seed terms migrate the previously scattered regexes in routing.py / passages.py.
A generated artifact (written by the `build_thesaurus` management command on the
target machine, which scans the LAW corpus and 信息公开 OCR text) extends the
seed at runtime. Loading is lenient: a missing or corrupt artifact silently
falls back to the seed, so routing can never break on a bad file.
"""
import json
import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path

# 法条号：与 passages.ARTICLE_RE 保持同一来源，避免两处漂移。
ARTICLE_RE = re.compile(r'第[一二三四五六七八九十百千万零〇0-9]+条(?:之[一二三四五六七八九十0-9]+)?')

# 检索聚焦种子：用户问句里出现这些词时，LAW 段落抽取优先命中对应条款。
SEED_FOCUS = ('退场', '退出', '交接', '移交', '解除', '终止')

# Expand search terms only. Names, dates and the question sent to the expert
# stay verbatim. Avoid one-word substitutions such as 卡, 车 or 交.
SEARCH_CONCEPTS = (
    ('道路维修', '道路施工', '修路', '修马路', '道路检修'),
    ('门禁卡', '门卡', '出入卡', '进门卡'),
    ('补办', '重办', '补领'), ('充电棚', '电动车棚', '充电车棚'),
    ('检修', '修理', '维修', '保养', '维护'),
    ('携犬', '遛狗', '遛犬', '带狗', '狗狗', '犬只', '养犬'), ('牵引绳', '拴绳', '牵绳', '狗绳', '拉绳'),
    ('装修施工', '装修', '装潢'), ('楼道', '走廊', '楼梯间'),
    ('堆放杂物', '放东西', '堆杂物'), ('消防通道', '消防车道'),
    ('租赁', '出租', '租用'), ('渗水', '漏水'), ('诉讼', '打官司', '官司'),
    ('月卡', '月票'), ('值班', '坐班'),
)

# 生成器在 LAW 语料中探测的候选聚焦词（真实出现才会进入制品，保证高精度）。
LEGAL_FOCUS_CANDIDATES = (
    '退场', '退出', '交接', '移交', '解除', '终止', '交付', '资料', '公章', '账目',
    '公共收益', '维修资金', '表决', '投票', '选举', '换届', '筹备', '公示', '公告',
    '审计', '欠费', '缴费', '停车', '电梯', '门禁', '绿化', '安保', '改造', '维修',
    '服务合同', '前期物业', '承接查验', '物业费', '服务标准', '投诉', '调解', '诉讼',
    '判决', '裁定', '强制执行', '查封', '拍卖', '优先购买权', '共有部分', '专有部分',
    '业主大会', '业主委员会', '表决规则', '议事规则', '管理规约',
)

ARTIFACT_VERSION = 1
FOCUS_WEIGHT_MIN = 0.34
FOCUS_LIMIT = 300

_STRENGTHS = ('strong', 'weak')
_SOURCES = ('seed', 'rag_law', 'ocr_law')


@dataclass(frozen=True)
class KeywordEntry:
    keyword: str
    expert: str
    domain: str
    action: str
    tag: str
    strength: str = 'strong'
    weight: float = 1.0
    source: str = 'seed'
    pattern: bool = False  # True 时 keyword 是正则片段，不 re.escape
    focus: bool = False  # 纳入检索聚焦（passages.focus_terms）
    routable: bool = True  # False = 仅检索聚焦，不参与域路由（如“退场”）

    def __post_init__(self):
        if self.strength not in _STRENGTHS:
            raise ValueError('invalid strength')
        if self.source not in _SOURCES:
            raise ValueError('invalid source')
        if not (0.0 <= self.weight <= 1.0):
            raise ValueError('invalid weight')


# (keyword, expert, domain, action, tag, strength, pattern, focus)
_SEED_RAW = (
    # case
    *[(w, 'case', 'CASE', 'case', 'case', 'strong', False, False) for w in (
        '起诉', '诉讼', '立案', '开庭', '判决', '裁定', '仲裁', '上诉', '被告', '原告',
        '律师', '法院', '检察院', '司法', '强制执行', '纠纷', '案件', '调解', '答辩',
        '证据', '传票', '败诉', '胜诉', '执行异议', '官司')],
    # law strong（迁移自 _LEGAL_STRONG_RE；法条号保留为正则片段）
    *[(w, 'legal', 'LAW', 'legal', 'law', 'strong', False, False) for w in (
        '是否合法', '合法性', '法律依据', '违法', '侵权', '违约责任', '赔偿责任', '法律责任',
        '合同效力', '法条', '司法解释', '诉讼时效', '依法', '法定', '条例', '管理办法',
        '权利', '义务', '成立条件', '怎么成立', '如何成立', '表决规则', '议事规则', '筹备组')],
    (r'第[一二三四五六七八九十百0-9]+条', 'legal', 'LAW', 'legal', 'law', 'strong', True, False),
    # law weak（迁移自 _LEGAL_WEAK_RE；条例同时在 strong，保留原行为）
    *[(w, 'legal', 'LAW', 'legal', 'law', 'weak', False, False) for w in ('法律', '条例')],
    # finance
    *[(w, 'public', 'finance_summary', 'search', 'finance', 'strong', False, False) for w in (
        '财务', '收支', '账目', '账本', '账簿', '公共收益', '经营收益', '维修资金',
        '专项维修资金', '预算', '决算', '审计', '经费', '结余', '余额', '欠费', '缴费',
        '发票', '报表', '收入明细', '支出明细')],
    # knowledge
    *[(w, 'community', 'GENERAL', 'knowledge', 'knowledge', 'strong', False, False) for w in (
        '管理规约', '业主公约', '小区知识', '小区常识')],
    # public
    *[(w, 'public', 'public_info', 'search', 'public', 'strong', False, False) for w in (
        '业委会', '业主委员会', '换届', '选举', '公告', '通知', '公示', '决议', '会议纪要',
        '值班', '联系方式', '联系电话', '电话', '地址', '物业公司', '物业', '小区', '维修',
        '改造', '电梯', '停车', '门禁', '绿化', '保洁', '安保', '招标', '公章', '公共区域',
        '公共设施', '收费标准', '费用', '名单', '安排', '活动',
        '修路', '修马路', '门卡', '出入卡', '充电棚', '电动车棚', '充电车棚')],
    # 常见法规名（strong，同时作为检索聚焦词）— 扩展原有覆盖
    *[(w, 'legal', 'LAW', 'legal', 'law', 'strong', False, True) for w in (
        '民法典', '物业管理条例', '业主大会和业主委员会指导规则', '建设工程质量管理条例',
        '消防法', '住宅专项维修资金管理办法', '民法典物权编', '城市房地产管理法',
        '环境保护法', '噪声污染防治法', '行政处罚法', '行政强制法', '民事诉讼法',
        '仲裁法', '人民调解法', '突发事件应对法', '安全生产法', '合同法', '物权法',
        '公司法', '价格法', '反不正当竞争法', '消费者权益保护法')],
    # 法律概念（strong，扩展路由语义）
    *[(w, 'legal', 'LAW', 'legal', 'law', 'strong', False, False) for w in (
        '合同解除', '解除合同', '应诉', '裁判', '复议', '行政处罚', '违约', '法律效力',
        '无效', '撤销', '抗辩', '举证', '能否要求', '有权要求', '无权', '追责', '承担责任')],
)

_seed_list = [
    KeywordEntry(keyword=k, expert=e, domain=d, action=a, tag=t, strength=s, pattern=p, focus=f)
    for (k, e, d, a, t, s, p, f) in _SEED_RAW
]
# 聚焦种子词：只用于检索聚焦，routable=False —— 否则“什么时候退场”会被误路由到 legal。
for _w in SEED_FOCUS:
    _seed_list.append(KeywordEntry(keyword=_w, expert='legal', domain='LAW', action='legal',
                                   tag='law', strength='strong', focus=True, routable=False))
SEED = tuple(_seed_list)
del _seed_list

# 已知法规名正则（高精度）：取 routable 的法规名（排除“退场”等仅聚焦词），用于 OCR 打标与语料抽取。
_LAW_NAME_PATTERN = '|'.join(sorted(
    {e.keyword for e in SEED if e.tag == 'law' and e.focus and e.routable and not e.pattern},
    key=len, reverse=True))
KNOWN_LAW_RE = re.compile(_LAW_NAME_PATTERN) if _LAW_NAME_PATTERN else None
# 书名号中的法规名（高精度，避免贪婪后缀匹配把上下文误当法规名）。
_LAW_BRACKET_RE = re.compile(r'《([^》]{2,40})》')
_LAW_SUFFIX_RE = re.compile(r'(?:法典|法|条例|规定|规则|办法|细则|司法解释)$')


def extract_law_names(text):
    """从文本中抽取法规名：书名号内（后缀合法）+ 已知法规名。高精度、无上下文噪音。"""
    if not isinstance(text, str) or not text:
        return []
    names = []
    for m in _LAW_BRACKET_RE.finditer(text):
        name = m.group(1).strip()
        if _LAW_SUFFIX_RE.search(name):
            names.append(name)
    if KNOWN_LAW_RE is not None:
        names.extend(m.group(0) for m in KNOWN_LAW_RE.finditer(text))
    return list(dict.fromkeys(names))

_LOCK = threading.Lock()
_STATE = {'sig': None, 'entries': None, 'rules': None, 'focus': None, 'groups': None}


def _artifact_path():
    override = os.environ.get('CYBER_THESAURUS_PATH')
    if override:
        return Path(override)
    import sys
    if 'test' in sys.argv:
        # 测试环境不读仓库内制品，保证用例与生产语料隔离；需要制品的用例显式设置环境变量。
        import tempfile
        return Path(tempfile.gettempdir()) / 'ocap_cyber_thesaurus_test_nonexistent.json'
    from django.conf import settings
    return Path(settings.BASE_DIR) / 'var' / 'cyber' / 'thesaurus.json'


def _artifact_signature():
    path = _artifact_path()
    try:
        stat = path.stat()
    except OSError:
        return ('missing', 0)
    return (str(path), stat.st_mtime_ns)


def _read_artifact():
    """读取并校验制品；任何异常返回 None（调用方回退种子）。"""
    path = _artifact_path()
    try:
        with path.open('r', encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get('version') != ARTIFACT_VERSION:
        return None
    raw = data.get('entries')
    if not isinstance(raw, list):
        return None
    result = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        try:
            result.append(KeywordEntry(
                keyword=str(row['keyword']),
                expert=str(row['expert']),
                domain=str(row['domain']),
                action=str(row['action']),
                tag=str(row.get('tag', 'law')),
                strength=str(row.get('strength', 'strong')),
                weight=float(row.get('weight', 0.8)),
                source=str(row.get('source', 'rag_law')),
                pattern=bool(row.get('pattern', False)),
                focus=bool(row.get('focus', False)),
                routable=bool(row.get('routable', True)),
            ))
        except (KeyError, TypeError, ValueError):
            continue
    return result


def _merge(generated):
    """种子 ∪ 制品：按 (keyword, domain) 去重，制品覆盖权重/来源但保留种子 strength。"""
    merged = {}
    for entry in SEED:
        merged[(entry.keyword, entry.domain)] = entry
    if generated:
        for entry in generated:
            key = (entry.keyword, entry.domain)
            existing = merged.get(key)
            if existing is not None:
                # 保留种子的 strength/pattern/focus/routable，制品仅更新 weight/source
                merged[key] = KeywordEntry(
                    keyword=existing.keyword, expert=existing.expert, domain=existing.domain,
                    action=existing.action, tag=existing.tag, strength=existing.strength,
                    weight=entry.weight, source=entry.source, pattern=existing.pattern,
                    focus=existing.focus, routable=existing.routable)
            else:
                merged[key] = entry
    return tuple(merged.values())


def load(force=False):
    """返回合并后的条目元组；按制品 mtime 缓存，缺失/损坏回退纯种子。"""
    sig = _artifact_signature()
    with _LOCK:
        if not force and _STATE['sig'] == sig and _STATE['entries'] is not None:
            return _STATE['entries']
        generated = _read_artifact()
        entries = _merge(generated)
        _STATE.update(sig=sig, entries=entries, rules=None, focus=None, groups=None)
        return entries


def _group_key(entry):
    return (entry.tag, entry.strength)


def _compile(entries):
    parts = []
    for entry in entries:
        parts.append(entry.keyword if entry.pattern else re.escape(entry.keyword))
    if not parts:
        return None
    return re.compile('|'.join(parts))


def _build():
    # 只把 routable 条目编译进域路由；routable=False（如“退场”）仅服务检索聚焦。
    entries = [e for e in load() if e.routable]
    groups = {}
    for entry in entries:
        groups.setdefault(_group_key(entry), []).append(entry)
    compiled = {key: _compile(value) for key, value in groups.items()}
    # 优先级与原 _INTENT_RULES 一致：case → law_strong → finance → knowledge → law_weak → public
    order = [('case', 'strong'), ('law', 'strong'), ('finance', 'strong'),
             ('knowledge', 'strong'), ('law', 'weak'), ('public', 'strong')]
    rules = []
    for key in order:
        pattern = compiled.get(key)
        if pattern is None:
            continue
        sample = groups[key][0]
        rules.append((pattern, sample.action, sample.domain, key[1]))
    return tuple(rules), compiled


def intent_rules():
    """按优先级返回 [(compiled_re, action, domain, strength), ...]，按词库签名缓存。"""
    with _LOCK:
        if _STATE['rules'] is not None:
            return _STATE['rules']
    rules, groups = _build()
    with _LOCK:
        if _STATE['rules'] is None:
            _STATE['rules'] = rules
            _STATE['groups'] = groups
        return _STATE['rules']


def group_pattern(tag, strength='strong'):
    """返回某 (tag, strength) 组的编译正则（供 routing guard 使用），无则 None。"""
    with _LOCK:
        if _STATE['groups'] is None:
            rules, groups = _build()
            _STATE['rules'] = rules
            _STATE['groups'] = groups
        else:
            groups = _STATE['groups']
    return groups.get((tag, strength))


def law_focus_terms():
    """种子聚焦词 ∪ 制品中 tag=law 且 weight 达阈值的词；去重保序，上限 FOCUS_LIMIT。"""
    with _LOCK:
        if _STATE['focus'] is not None:
            return _STATE['focus']
    entries = load()
    seen = set()
    result = []
    for entry in entries:
        if entry.tag != 'law':
            continue
        is_seed_focus = entry.source == 'seed' and entry.keyword in SEED_FOCUS
        if not (entry.focus or is_seed_focus):
            continue
        if entry.source != 'seed' and entry.weight < FOCUS_WEIGHT_MIN:
            continue
        if entry.keyword in seen:
            continue
        seen.add(entry.keyword)
        result.append(entry.keyword)
        if len(result) >= FOCUS_LIMIT:
            break
    value = tuple(result)
    with _LOCK:
        if _STATE['focus'] is None:
            _STATE['focus'] = value
        return _STATE['focus']


def classify_law(text):
    """判定文本是否引用法律法规；命中则返回引用的法规名、法条号、聚焦词。"""
    if not isinstance(text, str) or not text:
        return False, [], [], []
    laws = extract_law_names(text)
    articles = list(dict.fromkeys(ARTICLE_RE.findall(text)))
    focus = [term for term in law_focus_terms() if term in text]
    # 引用法规 = 明确提到法规名，或（出现法条号 且 有法律标记词）
    markers = ('法', '条例', '规定', '规则', '办法', '司法解释', '条')
    has_marker = any(m in text for m in markers)
    is_law = bool(laws) or (bool(articles) and has_marker)
    return is_law, laws, articles, focus


def reset():
    """测试用：清空运行时缓存。"""
    with _LOCK:
        _STATE.update(sig=None, entries=None, rules=None, focus=None, groups=None)
