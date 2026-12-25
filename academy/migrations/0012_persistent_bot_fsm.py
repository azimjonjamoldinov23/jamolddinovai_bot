from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0011_finalize_canonical_tariffs"),
    ]

    operations = [
        migrations.CreateModel(
            name="BotFSMState",
            fields=[
                (
                    "key",
                    models.CharField(
                        max_length=64,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("state", models.CharField(blank=True, max_length=255, null=True)),
                ("data", models.JSONField(blank=True, default=dict)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "academy_botfsmstate",
            },
        ),
    ]
