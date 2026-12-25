from django.db import migrations


def remove_duplicate_plans(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")
    specifications = (
        ("START", 25000, 1),
        ("PLUS", 50000, 2),
        ("PREMIUM", 75000, 3),
    )
    for canonical_title, price, sort_order in specifications:
        matching = []
        for plan in CoursePlan.objects.all():
            title = (
                plan.title.upper()
                .replace("PRO", "PLUS")
                .replace("🚀", "")
                .replace("⚡", "")
                .replace("👑", "")
                .replace("🥉", "")
                .replace("🥈", "")
                .strip()
            )
            if title == canonical_title:
                matching.append(plan)
        canonical = next(
            (plan for plan in matching if plan.title == canonical_title),
            matching[0] if matching else None,
        )
        if canonical is None:
            canonical = CoursePlan.objects.create(
                title=canonical_title,
                price=price,
                sort_order=sort_order,
                is_active=True,
            )
        canonical.title = canonical_title
        canonical.price = price
        canonical.sort_order = sort_order
        canonical.is_active = True
        canonical.save(update_fields=["title", "price", "sort_order", "is_active"])
        for duplicate in matching:
            if duplicate.pk != canonical.pk:
                duplicate.is_active = False
                duplicate.save(update_fields=["is_active"])


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0005_admin_platform_extensions"),
    ]

    operations = [
        migrations.RunPython(remove_duplicate_plans, migrations.RunPython.noop),
    ]
