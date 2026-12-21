from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("claims", "0005_claim_account")]
    operations = [
        migrations.AddField(model_name="claim", name="category",
                            field=models.CharField(max_length=32, blank=True, default="")),
    ]
