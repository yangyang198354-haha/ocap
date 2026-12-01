"""信息公开阅读、点赞及留言；手写迁移，仅新增数据表。"""
from django.db import migrations, models
import django.db.models.deletion


def ensure_comment_unicode(apps, schema_editor):
    # 连接使用 utf8mb4 并不保证数据库默认字符集相同；新留言表必须能保存四字节表情。
    if schema_editor.connection.vendor == "mysql":
        table = schema_editor.quote_name(apps.get_model("content", "PostComment")._meta.db_table)
        schema_editor.execute(f"ALTER TABLE {table} CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")


class Migration(migrations.Migration):
    dependencies = [("content", "0005_contentpost_publication"), ("accounts", "0004_user_profile_fields")]

    operations = [
        migrations.CreateModel(
            name="PostRead",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("post", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="reads", to="content.contentpost")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="accounts.user")),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("post", "user"), name="uniq_content_post_read")]},
        ),
        migrations.CreateModel(
            name="PostLike",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("post", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="likes", to="content.contentpost")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="accounts.user")),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("post", "user"), name="uniq_content_post_like")]},
        ),
        migrations.CreateModel(
            name="PostComment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("body", models.TextField(max_length=1000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("post", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="comments", to="content.contentpost")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="accounts.user")),
                ("parent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="replies", to="content.postcomment")),
                ("root", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="thread_replies", to="content.postcomment")),
            ],
            options={"ordering": ["-id"], "indexes": [models.Index(fields=["post", "root", "id"], name="content_comment_thread_idx")]},
        ),
        migrations.CreateModel(
            name="CommentLike",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("comment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="likes", to="content.postcomment")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="accounts.user")),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("comment", "user"), name="uniq_content_comment_like")]},
        ),
        migrations.RunPython(ensure_comment_unicode, migrations.RunPython.noop, atomic=False),
    ]
