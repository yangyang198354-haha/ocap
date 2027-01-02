"""MOD-441: build the keyword->expert thesaurus from the live corpus.

Scans two sources WITHOUT calling any LLM/embedding provider (pure DB + regex,
safe to run offline and on the target machine):
  1. RAG LAW corpus  -> CyberDocument(kind='LAW') chunks; already tagged as law.
  2. 信息公开 OCR     -> ContentPostSearch.body_text / ocr_text; law references are
                         tagged by rule (law name or article number + markers).

Writes ``var/cyber/thesaurus.json`` (override with CYBER_THESAURUS_PATH), which
``apps.cyber.thesaurus`` merges over its seed at runtime. A corrupt or missing
artifact never affects routing (seed fallback). Use ``--dry-run`` to preview,
``--report`` to also emit a human-readable CSV.
"""
import csv
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import F

from apps.content.models import ContentPostSearch
from apps.cyber import thesaurus
from apps.cyber.models import CyberChunk

_DEFAULT_OCR_LIMIT = 5000


def _entry_dict(entry):
    return {
        'keyword': entry.keyword, 'expert': entry.expert, 'domain': entry.domain,
        'action': entry.action, 'tag': entry.tag, 'strength': entry.strength,
        'weight': entry.weight, 'source': entry.source, 'pattern': entry.pattern,
        'focus': entry.focus, 'routable': entry.routable,
    }


class Command(BaseCommand):
    help = '扫描 RAG 法规库与信息公开 OCR，生成关键词→专家词库制品。'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='只打印统计，不写文件')
        parser.add_argument('--limit', type=int, default=None,
                            help='OCR 扫描条数上限（默认 5000，环境变量 CYBER_THESAURUS_OCR_LIMIT）')
        parser.add_argument('--report', action='store_true', help='额外输出 CSV 报告便于人工审阅')

    def handle(self, *args, **options):
        limit = options['limit']
        if limit is None:
            try:
                limit = int(os.environ.get('CYBER_THESAURUS_OCR_LIMIT', _DEFAULT_OCR_LIMIT))
            except ValueError:
                limit = _DEFAULT_OCR_LIMIT
        if not 1 <= limit <= 200000:
            raise CommandError('limit must be 1..200000', returncode=2)

        law_docs, rag_law_counts, rag_focus_counts = self._scan_rag_law()
        ocr_scanned, ocr_posts, ocr_law_counts, ocr_focus_counts = self._scan_ocr(limit)

        # 合并法规名计数（RAG 文档标题权重最高）与聚焦词计数
        law_counts = Counter()
        law_counts.update(rag_law_counts)
        for name, cnt in ocr_law_counts.items():
            law_counts[name] += cnt
        focus_counts = Counter()
        focus_counts.update(rag_focus_counts)
        focus_counts.update(ocr_focus_counts)

        entries = self._build_entries(law_docs, law_counts, focus_counts)
        stats = {
            'rag_law_docs': len(law_docs),
            'ocr_scanned': ocr_scanned,
            'ocr_law_tagged': len(ocr_posts),
            'keywords': len(entries),
            'generated_at': datetime.now(timezone.utc).isoformat(),
        }
        artifact = {
            'version': thesaurus.ARTIFACT_VERSION,
            'generated_at': stats['generated_at'],
            'entries': [_entry_dict(e) for e in entries],
            'ocr_law_posts': ocr_posts,
            'stats': stats,
        }

        self._print_summary(stats, law_counts, focus_counts)

        if options['dry_run']:
            self.stdout.write(self.style.WARNING('[dry-run] 未写入制品文件'))
            return

        path = thesaurus._artifact_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', encoding='utf-8') as fh:
            json.dump(artifact, fh, ensure_ascii=False, indent=2)
        self.stdout.write(self.style.SUCCESS(f'词库制品已写入: {path}'))

        if options['report']:
            self._write_report(path.with_suffix('.csv'), entries, ocr_posts)
            self.stdout.write(self.style.SUCCESS(f'CSV 报告已写入: {path.with_suffix(".csv")}'))

    # -- 扫描 RAG 法规库 ------------------------------------------------------
    def _scan_rag_law(self):
        from apps.cyber.models import valid_period, library_filter
        rows = (CyberChunk.objects
                .filter(valid_period('document__'), library_filter('LAW', 'document__'), document__active=True, document__state='READY',
                        revision=F('document__revision'))
                .select_related('document')
                .defer('embedding')
                .order_by('document_id', 'chunk_no')
                .iterator(chunk_size=200))
        law_counts, focus_counts = Counter(), Counter()
        docs = {}
        for row in rows:
            doc_id = row.document_id
            docs.setdefault(doc_id, row.document.title)
            title = row.document.title or ''
            if title:
                law_counts[title.strip()] += 1
            is_law, laws, _articles, focus = thesaurus.classify_law(row.text or '')
            if is_law:
                for name in laws:
                    law_counts[name] += 1
            for term in focus:
                focus_counts[term] += 1
        return docs, law_counts, focus_counts

    # -- 扫描信息公开 OCR ----------------------------------------------------
    def _scan_ocr(self, limit):
        rows = (ContentPostSearch.objects
                .exclude(body_text='', ocr_text='')
                .select_related('post')
                .only('body_text', 'ocr_text', 'post__title', 'post__id')
                .order_by('pk')[:limit]
                .iterator(chunk_size=200))
        posts, law_counts, focus_counts = [], Counter(), Counter()
        scanned = 0
        for idx in rows:
            scanned += 1
            text = ((idx.body_text or '') + '\n' + (idx.ocr_text or '')).strip()
            if not text:
                continue
            is_law, laws, articles, focus = thesaurus.classify_law(text)
            if not is_law:
                continue
            for name in laws:
                law_counts[name] += 1
            for term in focus:
                focus_counts[term] += 1
            posts.append({
                'post_id': idx.post_id,
                'title': (idx.post.title if idx.post else '') or '',
                'matched_laws': laws,
                'articles': articles,
                'focus': focus,
            })
        return scanned, posts, law_counts, focus_counts

    # -- 构建条目 ------------------------------------------------------------
    def _build_entries(self, law_docs, law_counts, focus_counts):
        entries = {}
        # 法规名：来自 LAW 文档标题 / 引用 / OCR 引用 → strong 路由 + 检索聚焦
        for name, count in law_counts.items():
            name = name.strip()
            if len(name) < 2 or len(name) > 40:
                continue
            weight = min(1.0, 0.5 + 0.1 * count)
            entries[name] = thesaurus.KeywordEntry(
                keyword=name, expert='legal', domain='LAW', action='legal',
                tag='law', strength='strong', weight=round(weight, 3),
                source='ocr_law' if name not in law_docs.values() else 'rag_law',
                focus=True)
        # 聚焦词：仅收录语料中真实出现的候选词（高精度）
        for term, count in focus_counts.items():
            if term in entries:
                continue
            weight = min(1.0, 0.4 + 0.1 * count)
            if weight < thesaurus.FOCUS_WEIGHT_MIN:
                continue
            entries[term] = thesaurus.KeywordEntry(
                keyword=term, expert='legal', domain='LAW', action='legal',
                tag='law', strength='strong', weight=round(weight, 3),
                source='rag_law', focus=True, routable=False)
        return list(entries.values())

    # -- 输出 ----------------------------------------------------------------
    def _print_summary(self, stats, law_counts, focus_counts):
        self.stdout.write('== 赛博词库构建统计 ==')
        self.stdout.write(f"RAG 法规文档: {stats['rag_law_docs']}")
        self.stdout.write(f"OCR 扫描: {stats['ocr_scanned']}  其中法规引用: {stats['ocr_law_tagged']}")
        self.stdout.write(f"生成关键词条目: {stats['keywords']}")
        if law_counts:
            top = ', '.join(f'{k}({v})' for k, v in law_counts.most_common(10))
            self.stdout.write(f'高频法规名: {top}')
        if focus_counts:
            top = ', '.join(f'{k}({v})' for k, v in focus_counts.most_common(10))
            self.stdout.write(f'高频聚焦词: {top}')

    def _write_report(self, csv_path, entries, ocr_posts):
        with csv_path.open('w', encoding='utf-8-sig', newline='') as fh:
            writer = csv.writer(fh)
            writer.writerow(['keyword', 'expert', 'domain', 'action', 'tag',
                             'strength', 'weight', 'source', 'focus'])
            for e in sorted(entries, key=lambda x: (x.tag, -x.weight, x.keyword)):
                writer.writerow([e.keyword, e.expert, e.domain, e.action, e.tag,
                                 e.strength, e.weight, e.source, e.focus])
            writer.writerow([])
            writer.writerow(['--- OCR 法规引用帖子 ---'])
            writer.writerow(['post_id', 'title', 'matched_laws', 'articles', 'focus'])
            for post in ocr_posts:
                writer.writerow([post['post_id'], post['title'],
                                 '、'.join(post['matched_laws']),
                                 '、'.join(post['articles']),
                                 '、'.join(post['focus'])])
