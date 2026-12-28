from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("content", "0008_contentpostsearch_fulltext")]
    operations = [
        migrations.CreateModel(
            name="WechatArticle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source", models.CharField(max_length=64)),
                ("article_id", models.CharField(max_length=160)),
                ("position", models.PositiveIntegerField()),
                ("title", models.CharField(max_length=200)),
                ("published_at", models.DateTimeField()),
                ("post", models.OneToOneField(null=True, on_delete=models.SET_NULL, to="content.contentpost")),
                ("version", models.CharField(blank=True, max_length=64)),
                ("local_version", models.CharField(blank=True, max_length=64)),
                ("candidates", models.JSONField(default=list)),
                ("decision", models.CharField(blank=True, max_length=32)),
                ("missed", models.PositiveIntegerField(default=0)),
                ("withdrawn", models.BooleanField(default=False)),
            ],
            options={"constraints": [models.UniqueConstraint(
                fields=("source", "article_id", "position"), name="uniq_wechat_article")]},
        ),
    ]
