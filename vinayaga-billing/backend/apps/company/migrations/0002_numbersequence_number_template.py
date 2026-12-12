from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("company", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="numbersequence",
            name="number_template",
            field=models.CharField(
                default="{PREFIX}/{FY}/{NUM}",
                help_text="Use {PREFIX}, {FY}, and {NUM}, e.g. {PREFIX}/{FY}/{NUM} or {PREFIX}-{NUM}",
                max_length=80,
            ),
        ),
    ]