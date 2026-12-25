from django.db import migrations, models


DEFAULT_PLANS = [
    {
        "title": "START",
        "description": (
            "AI orqali video yaratish asoslari. Google Flow bilan ishlash, prompt "
            "yozish, rasmlarni jonlantirish va ilk professional videolarni yaratish."
        ),
        "price": 25000,
        "sort_order": 1,
    },
    {
        "title": "PRO",
        "description": (
            "AI video yaratish bo'yicha chuqurlashtirilgan ta'lim. Professional "
            "promptlar, kadrlar, personajlar izchilligi, ovoz, montaj va Reels uchun "
            "videolar tayyorlash."
        ),
        "price": 50000,
        "sort_order": 2,
    },
    {
        "title": "PREMIUM",
        "description": (
            "AI video yaratish bo'yicha to'liq professional ta'lim. Murakkab "
            "sahnalar, cinematic videolar, reklama roliklari, hikoyaviy kontent, "
            "Reels strategiyasi va amaliy loyihalar."
        ),
        "price": 75000,
        "sort_order": 3,
    },
]


def create_default_plans(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")
    for plan in DEFAULT_PLANS:
        if not CoursePlan.objects.filter(title=plan["title"]).exists():
            plan_defaults = {**plan, "is_active": True}
            CoursePlan.objects.create(**plan_defaults)


class Migration(migrations.Migration):

    dependencies = [
        ("academy", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="CoursePreview",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("title", models.CharField(max_length=120)),
                (
                    "telegram_file_id",
                    models.CharField(
                        help_text="Telegram video file_id",
                        max_length=300,
                    ),
                ),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
            ],
            options={
                "ordering": ["sort_order", "id"],
            },
        ),
        migrations.RunPython(create_default_plans, migrations.RunPython.noop),
    ]
