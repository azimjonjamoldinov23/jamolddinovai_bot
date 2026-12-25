from django.db import migrations


def normalize_course_plans(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")
    definitions = [
        ("START", "Boshlang'ich AI video ta'limi. Video uchun g'oya topish, professional prompt yozish, AI yordamida video tayyorlash va mustaqil video darsliklar.", 25000, 1),
        ("PLUS", "START tarifidagi barcha darslar va qo'shimcha: 3D trendi, kreditni tejash, kino tili, personaj izchilligi, serial videolar, algoritm va AI video orqali pul topish.", 50000, 2),
        ("PREMIUM", "START + PLUS tariflaridagi barcha imkoniyatlar, shaxsiy Telegram ta'limi, individual onlayn darslar, jonli savol-javob, promptlar va Instagram profil tahlili.", 75000, 3),
    ]
    aliases = {
        "START": ("START",),
        "PLUS": ("PLUS", "PRO"),
        "PREMIUM": ("PREMIUM",),
    }
    for title, description, price, sort_order in definitions:
        matching = []
        for plan in CoursePlan.objects.all():
            normalized = (
                plan.title.upper()
                .replace("🚀", "")
                .replace("⚡", "")
                .replace("👑", "")
                .replace("🥈", "")
                .replace("🥉", "")
                .strip()
            )
            if normalized in aliases[title]:
                matching.append(plan)
        canonical = next((plan for plan in matching if plan.title == title), None)
        if canonical is None:
            canonical = matching[0] if matching else None
        if canonical is None:
            canonical = CoursePlan.objects.create(
                title=title,
                description=description,
                price=price,
                sort_order=sort_order,
                is_active=True,
            )
        else:
            canonical.title = title
            canonical.description = description
            canonical.price = price
            canonical.sort_order = sort_order
            canonical.is_active = True
            canonical.save(update_fields=["title", "description", "price", "sort_order", "is_active"])
        for duplicate in matching:
            if duplicate.pk != canonical.pk:
                duplicate.is_active = False
                duplicate.save(update_fields=["is_active"])


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0003_full_course_platform"),
    ]

    operations = [
        migrations.RunPython(normalize_course_plans, migrations.RunPython.noop),
    ]
