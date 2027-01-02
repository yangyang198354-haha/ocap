"""Stable section boundaries shared by preview, publication and version comparison."""
import re
from collections import Counter

from .passages import article_key

NUMBER = r'[一二三四五六七八九十百千万零〇两0-9]+'
HEADING = re.compile(r'(?:^|(?<=[。！？；\n]))[ \t　]*(第\s*'+NUMBER+r'\s*[章节条](?:之'+NUMBER+r')?)', re.M)
PARAGRAPH = re.compile(r'\n+|(?=[（(]'+NUMBER+r'[）)])')


def sections(pages):
    chapter, section = '', ''
    counts = Counter()
    result = []

    def add(label, text, loc):
        text = text.strip()
        if not text:
            return
        parent = ' / '.join(filter(None, [chapter, section]))
        base = article_key(label) if '条' in label else parent or loc
        counts[base] += 1
        result.append(dict(id=f'{base}:{counts[base]}', chapter=parent, label=label or '正文',
                           locator=loc, text=text))

    for loc, text in pages:
        start, label = 0, ''
        for match in HEADING.finditer(text):
            head = re.sub(r'\s+', '', match[1])
            if head.endswith(('章', '节')):
                add(label, text[start:match.start()], loc)
                end = text.find('\n', match.end())
                title = text[match.start():end if end >= 0 else len(text)].strip()
                title = title if len(title) <= 32 else head
                if head.endswith('章'):
                    chapter, section = title, ''
                else:
                    section = title
                start, label = match.start(), ''
                continue
            prefix = text[start:match.start()].strip()
            if label or (prefix and prefix not in (chapter, section)):
                add(label, prefix, loc)
            label, start = head, match.start()
        add(label, text[start:], loc)
    return result


def pieces(items, config):
    mode = config.get('mode', 'article')
    skip, cuts = set(config.get('skip', [])), set(config.get('cut', []))
    groups = []
    merge = False
    for row in items:
        key = row['id']
        if key in skip:
            merge = False
            continue
        split = (mode == 'paragraph') != (key in cuts)
        texts = PARAGRAPH.split(row['text']) if split else [row['text']]
        for text in texts:
            text = text.strip()
            if not text:
                continue
            if (mode == 'chapter' and merge and not split and groups[-1]['chapter'] == row['chapter']
                    and groups[-1]['locator'] == row['locator'] and len(groups[-1]['text']) + len(text) < 800):
                groups[-1]['text'] += '\n' + text
                groups[-1]['ids'].append(key)
                continue
            # Preserve the 100-character overlap used by passage reconstruction.
            # Preserve the source context even if a paragraph is retrieved on its own.
            offset = 0
            while offset < len(text):
                prefix = ''
                if row['chapter'] and (offset or not text.startswith(row['chapter'])):
                    prefix = row['chapter'] + '\n'
                if row['label'] != '正文' and (offset or not text.startswith(row['label'])):
                    prefix += row['label'] + ' '
                end = offset + 800 - len(prefix[:160])
                groups.append(dict(ids=[key], locator=row['locator'], chapter=row['chapter'],
                                   text=prefix[:160] + text[offset:end]))
                if end >= len(text):
                    break
                offset = end - 100
        merge = not split
    return groups


def source_pages(doc, revision):
    source = doc.sources.filter(revision=revision).first()
    if source:
        return source.pages
    # Older indexes used 800 characters with a stride of 700. Never call OCR
    # or an external model from a read-only preview.
    pages = []
    for loc, text in doc.chunks.filter(revision=revision).order_by('chunk_no').values_list('locator', 'text'):
        if pages and pages[-1][0] == loc and pages[-1][1][-100:] == text[:100]:
            pages[-1][1] += text[100:]
        else:
            pages.append([loc, text])
    # Legacy DOCX indexes inserted a newline between formatting runs.
    # Recover paragraph boundaries without losing previously extracted image text.
    if not pages or any(loc == 'body' for loc, _ in pages):
        from xml.etree.ElementTree import ParseError as XMLParseError
        from zipfile import BadZipFile
        from apps.core.errors import ApiError
        from .kb_admin import file_path
        from .parsers import extract, ParseError
        origin = doc if doc.revision == revision else doc.originals.filter(revision=revision).first()
        if origin and origin.private_path.lower().endswith(('.txt', '.docx')):
            try:
                body = list(extract(file_path(origin), docx_text_only=True))
            except (ValueError, OSError, RuntimeError, ParseError, XMLParseError, BadZipFile, ApiError):
                return pages
            return body + [page for page in pages if page[0] != 'body']
    return pages
