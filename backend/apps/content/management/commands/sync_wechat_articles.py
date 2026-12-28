from django.core.management.base import BaseCommand, CommandError

from apps.content.wx_sync import tick


class Command(BaseCommand):
    help = "按管理后台设置执行一次到期的公众号增量同步"

    def handle(self, *args, **options):
        log = tick()
        if log:
            self.stdout.write(f"公众号同步{log['status']} {log['counts']}")
            if log["errors"]:
                raise CommandError("同步有失败项，请在平台账户查看脱敏日志")
