"""MySQL ngram FULLTEXT for publication body/OCR search; no-op on other vendors."""
import warnings

from django.db import DatabaseError, migrations

INDEXES = (
    ('content_post_search_body_ft', 'body_text'),
    ('content_post_search_ocr_ft', 'ocr_text'),
)


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != 'mysql':
        return
    for name, column in INDEXES:
        try:
            schema_editor.execute(
                f'ALTER TABLE content_contentpostsearch ADD FULLTEXT INDEX {name} ({column}) WITH PARSER ngram'
            )
        except DatabaseError as error:
            # 索引不可用时不阻塞部署，查询层会回退到 LIKE。
            warnings.warn(f'FULLTEXT index {name} skipped: {error}', RuntimeWarning)


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != 'mysql':
        return
    for name, _ in INDEXES:
        try:
            schema_editor.execute(f'ALTER TABLE content_contentpostsearch DROP INDEX {name}')
        except DatabaseError:
            pass


class Migration(migrations.Migration):
    # MySQL 的 DDL 不能在事务里执行，Django 默认 atomic=True 会拒绝并跳过索引。
    atomic = False
    dependencies = [('content', '0007_contentpostsearch_alter_contentjob_kind_mediatext')]
    operations = [migrations.RunPython(forwards, backwards)]
