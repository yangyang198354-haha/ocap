"""Reconstruct indexed overlaps and retain complete, attributable articles."""
import hashlib
import re

from .thesaurus import ARTICLE_RE as ARTICLE, SEED_FOCUS, law_focus_terms

FOCUS = SEED_FOCUS


def article_key(heading):
    """Compare 第69条 and 第六十九条 without rewriting the cited heading."""
    def number(match):
        raw = match[0]
        digits = {char: i for i, char in enumerate('零一二三四五六七八九')}
        digits['〇'] = 0
        units = {'十': 10, '百': 100, '千': 1000, '万': 10000}
        total = part = 0
        for char in raw:
            if char in units:
                total += (part or 1) * units[char]
                part = 0
            else:
                part = part * 10 + digits[char]
        return str(total + part)
    return re.sub(r'[一二三四五六七八九十百千万零〇]+', number, heading)


def focus_terms():
    """种子聚焦词 ∪ 词库从真实语料富集的法律聚焦词（内部按制品 mtime 缓存）。"""
    return law_focus_terms()


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def passages(rows):
    """Only join consecutive chunks with an exact ingestion overlap."""
    runs = []
    for row in sorted(rows, key=lambda row: row.chunk_no):
        if runs and row.chunk_no == runs[-1][2] + 1 and runs[-1][0][-100:] == row.text[:100]:
            text, spans, _ = runs[-1]
            offset = len(text) - 100
            runs[-1] = (text + row.text[100:], spans + [(row.pk, offset, offset + len(row.text))], row.chunk_no)
        else:
            runs.append((row.text, [(row.pk, 0, len(row.text))], row.chunk_no))
    for text, spans, _ in runs:
        matches = list(ARTICLE.finditer(text))
        # A heading must begin a paragraph, not a cross-reference inside a clause.
        headings = [m for m in matches if m.start() == 0 or text[m.start()-1] in '\n\r']
        for index, match in enumerate(headings):
            end = headings[index+1].start() if index+1 < len(headings) else len(text)
            excerpt = text[match.start():end].strip()
            # Overlong articles are omitted rather than silently losing conditions.
            if len(excerpt) <= 2400:
                boundary = headings[index+1].end() if index+1 < len(headings) else end
                ids = [pk for pk, first, last in spans if first < boundary and last > match.start()]
                yield match[0], excerpt, ids


def valid_reference(source):
    image_keys = {'evidence_version', 'images'} & source.keys()
    if image_keys:
        if source.get('kind') != 'public_info' or not str(source.get('source_id', '')).startswith('biz:public_info:') or image_keys != {'evidence_version', 'images'} or type(source['evidence_version']) is not int or source['evidence_version'] != 2 or not valid_images(source['images']):
            return False
    extra = {'article', 'chunk_ids', 'excerpt_hash'} & source.keys()
    return not extra or (extra == {'article', 'chunk_ids', 'excerpt_hash'}
        and isinstance(source['article'], str) and ARTICLE.fullmatch(source['article']) is not None
        and isinstance(source['chunk_ids'], list) and 1 <= len(source['chunk_ids']) <= 256
        and all(type(value) is int and value > 0 for value in source['chunk_ids'])
        and isinstance(source['excerpt_hash'], str) and re.fullmatch('[0-9a-f]{64}', source['excerpt_hash']) is not None)


def valid_images(images):
    from uuid import UUID
    if not isinstance(images, list) or len(images) > 40:
        return False
    for row in images:
        if not isinstance(row, dict) or set(row) != {'media_id', 'sha256', 'text_hash'}:
            return False
        try:
            if str(UUID(row['media_id'])) != row['media_id']:
                return False
        except (ValueError, TypeError, AttributeError):
            return False
        if any(not isinstance(row[key], str) or re.fullmatch('[0-9a-f]{64}', row[key]) is None for key in ('sha256', 'text_hash')):
            return False
    return True
