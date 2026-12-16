"""Bounded lexical features shared by retrieval and evidence selection."""
import re

_FILLER = re.compile(
    r'请问|请帮我|帮我查一下|什么时候|是什么|有什么|有哪些|什么|如何|怎么|最近|一下|这个|那个|'
    r'多久|几点|哪里|在哪|何时|期间|是否|可以|允许|规定|了吗'
)
_PUBLIC = re.compile(r'小区|公告|通知|公示|安排|信息公开')
_TOKEN = re.compile(r'[a-z0-9]{2,30}|[\u4e00-\u9fff]{2,}')


def terms(query, *, public=False):
    """Overlapping pairs retain 电梯 in 请查下电梯. Never join across removed words."""
    text = _FILLER.sub(' ', query.lower())

    def pairs(value):
        for word in _TOKEN.findall(value):
            if word.isascii():
                yield word
            else:
                for index in range(len(word) - 1):
                    yield word[index:index+2]

    specific = _PUBLIC.sub(' ', text) if public else text
    return tuple(dict.fromkeys(pairs(specific)))[:40] or tuple(dict.fromkeys(pairs(text)))[:40]


def coverage(keys, text, title):
    if not keys:
        return 0., 0.
    text, title = text.lower(), title.lower()
    title_hits = total = 0
    for key in keys:
        if key in title:
            title_hits += 1
            total += 1
        elif key in text:
            total += 1
    return total / len(keys), title_hits / len(keys)
