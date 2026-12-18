"""为信息公开文章补齐赛博检索索引，并把待识别图片排入内容 worker。"""
from django.core.management.base import BaseCommand, CommandError

from apps.content.models import ContentPost
from apps.content.search_index import SearchIndexService


class Command(BaseCommand):
    help = "回填信息公开文章的正文/OCR 检索索引（默认只处理已发布文章）"

    def add_arguments(self, parser):
        parser.add_argument("--post-id", type=int, action="append", default=[])
        parser.add_argument("--limit", type=int, default=0)
        parser.add_argument("--include-drafts", action="store_true")

    def handle(self, *args, **options):
        if options["limit"] < 0:
            raise CommandError("--limit 不能为负数")
        statuses = ["PUBLISHED", "DRAFT"] if options["include_drafts"] else ["PUBLISHED"]
        rows = ContentPost.objects.filter(status__in=statuses).order_by("pk")
        if options["post_id"]:
            rows = rows.filter(pk__in=options["post_id"])
        if options["limit"]:
            rows = rows[:options["limit"]]
        queued = 0
        processed = 0
        for post in rows.iterator():
            processed += 1
            if SearchIndexService.schedule(post, admin_id=0, admin_label="system",
                                           include_drafts=options["include_drafts"]):
                queued += 1
        self.stdout.write(f"processed={processed} ocr_queued={queued}")
