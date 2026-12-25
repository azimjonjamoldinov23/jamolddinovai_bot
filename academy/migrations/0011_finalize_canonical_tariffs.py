from django.db import migrations


def finalize_tariffs(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")

    specifications = [
        (
            "START",
            25000,
            1,
            "AI video yaratish asoslari, kreativ g‘oya, professional prompt, "
            "rasm va oddiy video generatsiya, montaj.",
        ),
        (
            "PLUS",
            50000,
            2,
            "START tarifidagi barcha darslar, 3D trendlar, kino tili, "
            "personaj izchilligi, uzun/serial videolar, montaj va daromad mavzulari.",
        ),
        (
            "PREMIUM",
            75000,
            3,
            "START va PLUS darslari, 2 bonus dars, shaxsiy Telegram ta’limi, "
            "individual darslar, jonli savol-javob, promptlar va Instagram tahlili.",
        ),
    ]

    for canonical, price, sort_order, description in specifications:
        matching = []
        for plan in CoursePlan.objects.all():
            normalized = (
                plan.title.upper()
                .replace("PRO", "PLUS")
                .replace("START 🚀", "START")
                .replace("PRO ⚡", "PLUS")
                .replace("PREMIUM 👑", "PREMIUM")
                .replace("🚀", "")
                .replace("⚡", "")
                .replace("👑", "")
                .replace("🥉", "")
                .replace("🥈", "")
                .strip()
            )
            if normalized == canonical:
                matching.append(plan)

        canonical_plan = next(
            (plan for plan in matching if plan.title == canonical),
            matching[0] if matching else None,
        )
        if canonical_plan is None:
            canonical_plan = CoursePlan.objects.create(
                title=canonical,
                price=price,
                description=description,
                is_active=True,
                sort_order=sort_order,
            )
        else:
            canonical_plan.title = canonical
            canonical_plan.price = price
            canonical_plan.description = description
            canonical_plan.sort_order = sort_order
            canonical_plan.is_active = True
            canonical_plan.save(update_fields=[
                "title",
                "price",
                "description",
                "sort_order",
                "is_active",
            ])
        for duplicate in matching:
            if duplicate.pk != canonical_plan.pk:
                duplicate.is_active = False
                duplicate.save(update_fields=["is_active"])

    for plan in CoursePlan.objects.all():
        if plan.title not in ("START", "PLUS", "PREMIUM"):
            plan.is_active = False
            plan.save(update_fields=["is_active"])


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0010_jamolddinov_brand_settings"),
    ]

    operations = [
        migrations.RunPython(finalize_tariffs, migrations.RunPython.noop),
    ]
