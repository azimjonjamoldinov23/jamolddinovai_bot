from django.db import migrations


def set_brand_settings(apps, schema_editor):
    CardSettings = apps.get_model("academy", "CardSettings")
    BotSetting = apps.get_model("academy", "BotSetting")
    Lesson = apps.get_model("academy", "Lesson")

    CardSettings.objects.update_or_create(
        id=1,
        defaults={
            "card_number": "4073 4200 8370 5412",
            "card_owner": "U*******X*******",
        },
    )
    setting = BotSetting.objects.order_by("-updated_at").first()
    if setting:
        setting.course_name = "JAMOLDDINOV.AI"
        setting.course_description = (
            "AI yordamida professional video yaratish, kreativ kontent tayyorlash "
            "va zamonaviy texnologiyalarni o'rganish platformasi."
        )
        setting.welcome_text = (
            "JAMOLDDINOV.AI platformasiga xush kelibsiz! "
            "AI yordamida professional video yaratish va zamonaviy texnologiyalarni o'rganing."
        )
        setting.help_text = (
            "Savolingizni yoki kurs bo‘yicha murojaatingizni yuboring. "
            "Murojaat administratorga yetkaziladi."
        )
        setting.save(update_fields=[
            "course_name",
            "course_description",
            "welcome_text",
            "help_text",
            "updated_at",
        ])
    Lesson.objects.filter(is_bonus=True).update(is_published=True)


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0009_jamolddinov_platform_services"),
    ]

    operations = [
        migrations.RunPython(set_brand_settings, migrations.RunPython.noop),
    ]
