from django.apps import AppConfig


class LedgerConfig(AppConfig):
    name = "apps.ledger"
    verbose_name = "收支台账"

    def ready(self) -> None:
        from django.conf import settings
        from django.db.models.signals import post_migrate

        if settings.MIGRATION_MODULES.get("ledger", "") is None:
            post_migrate.connect(_seed_syncdb, sender=self)

        from apps.approval.services import register_callbacks
        from apps.core.user_refs import register_user_reference

        from . import historical
        from .models import HistoricalExpenseBatch

        for field in ("imported_by", "voided_by"):
            register_user_reference(HistoricalExpenseBatch, field, on_conflict="move_all")

        register_callbacks("historical_expense_batch", on_approved=historical.on_approved,
                           on_rejected=historical.on_rejected,
                           on_withdrawn=historical.on_withdrawn)


def _seed_syncdb(sender, using, **kwargs):
    """无迁移的 syncdb 环境也使用相同初始字典。"""
    from importlib import import_module
    from django.db import connections

    apps = sender.apps
    if not apps.get_model("ledger", "LedgerCategory").objects.using(using).exists():
        with connections[using].schema_editor() as editor:
            import_module("apps.ledger.migrations.0009_ledger_category").seed(apps, editor)
