"""Adopt the existing OCR cache schema; scoped, hand-written migration."""
from django.db import migrations, models
import django.db.models.deletion


def backfill(apps, schema_editor):
    from apps.content.richtext import render_text, extract_media_ids
    Post = apps.get_model('content', 'ContentPost')
    Index = apps.get_model('content', 'ContentPostSearch')
    Media = apps.get_model('content', 'MediaItem')
    for post in Post.objects.iterator():
        doc = post.doc or {}
        try:
            body, ids = render_text(doc), extract_media_ids(doc)
        except (ValueError, TypeError, AttributeError):
            body, ids = '', []
        count = Media.objects.filter(pk__in=ids, media_type='IMAGE').count()
        Index.objects.get_or_create(post_id=post.pk, defaults={'body_text': body,
            'image_count': count, 'ocr_pending': count, 'ocr_state': 'PENDING' if count else 'NO_IMAGES'})


class Migration(migrations.Migration):
    dependencies = [('content', '0006_post_engagement')]
    operations = [
        migrations.CreateModel(name='ContentPostSearch', fields=[
            ('post', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True,
                related_name='search_index', serialize=False, to='content.contentpost')),
            ('body_text', models.TextField(blank=True, default='')),
            ('ocr_text', models.TextField(blank=True, default='')),
            ('image_count', models.PositiveIntegerField(default=0)),
            ('ocr_ready', models.PositiveIntegerField(default=0)),
            ('ocr_pending', models.PositiveIntegerField(default=0)),
            ('ocr_failed', models.PositiveIntegerField(default=0)),
            ('ocr_state', models.CharField(max_length=12, default='NO_IMAGES', choices=[
                ('NO_IMAGES', '无图片'), ('PENDING', '待识别'), ('PARTIAL', '部分完成'),
                ('COMPLETE', '已完成'), ('FAILED', '识别失败')])),
            ('updated_at', models.DateTimeField(auto_now=True)),
        ]),
        migrations.AlterField(model_name='contentjob', name='kind', field=models.CharField(max_length=16,
            choices=[('LLM_TEXT', '文案生成'), ('IMAGE_GEN', '配图生成'), ('VIDEO_GEN', '视频生成'),
                     ('DRAFT_PUSH', '保存草稿'), ('POST_INDEX', '检索索引')])),
        migrations.CreateModel(name='MediaText', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('sha256', models.CharField(max_length=64, blank=True, default='')),
            ('text', models.TextField(blank=True, default='')),
            ('state', models.CharField(max_length=8, default='EMPTY', choices=[
                ('READY', '已识别'), ('EMPTY', '无文字'), ('FAILED', '识别失败')])),
            ('error_code', models.CharField(max_length=32, blank=True, default='')),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('media', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                related_name='text', to='content.mediaitem')),
        ]),
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
