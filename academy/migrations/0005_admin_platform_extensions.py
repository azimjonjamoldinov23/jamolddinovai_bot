from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0004_normalize_course_plans"),
    ]

    operations = [
        migrations.AddField(
            model_name="telegramuser",
            name="phone",
            field=models.CharField(blank=True, max_length=30),
        ),
        migrations.CreateModel(
            name="BotSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("course_name", models.CharField(default="JAMOLDDINOV.AI", max_length=120)),
                ("course_description", models.TextField(blank=True)),
                ("welcome_text", models.TextField(blank=True)),
                ("help_text", models.TextField(blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.RunPython(
            lambda apps, schema_editor: apps.get_model("academy", "BotSetting").objects.get_or_create(
                id=1,
                defaults={
                    "course_name": "JAMOLDDINOV.AI",
                    "course_description": "Sun'iy intellekt yordamida professional video yaratish kursi.",
                    "welcome_text": "JAMOLDDINOV.AI platformasiga xush kelibsiz!",
                    "help_text": "Savolingizni yuboring. Admin tez orada siz bilan bog'lanadi.",
                },
            ),
            migrations.RunPython.noop,
        ),
    ]
