import django.db.models.deletion
from django.db import migrations, models


def upgrade_existing_plans(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")
    CoursePlan.objects.filter(title__iexact="PRO").update(title="PLUS")
    CoursePlan.objects.filter(title__iexact="PLUS").update(
        price=50000,
        sort_order=2,
        description=(
            "START tarifidagi barcha darslar va qo'shimcha: 3D trendi, kreditni tejash, "
            "kino tili, personaj izchilligi, serial videolar, algoritm va AI video orqali pul topish."
        ),
    )
    CoursePlan.objects.filter(title__iexact="START").update(
        price=25000,
        sort_order=1,
        description=(
            "Boshlang'ich AI video ta'limi. Video uchun g'oya topish, professional "
            "prompt yozish, AI yordamida video tayyorlash va mustaqil video darsliklar."
        ),
    )
    CoursePlan.objects.filter(title__iexact="PREMIUM").update(
        price=75000,
        sort_order=3,
        description=(
            "START + PLUS tariflaridagi barcha imkoniyatlar, shaxsiy Telegram ta'limi, "
            "individual onlayn darslar, jonli savol-javob, promptlar va Instagram profil tahlili."
        ),
    )
    plans = {
        plan.title.upper(): plan
        for plan in CoursePlan.objects.all()
    }
    start = plans.get("START")
    plus = plans.get("PLUS")
    premium = plans.get("PREMIUM")
    if start and plus and premium:
        for lesson in start.lessons.all():
            lesson.access_plans.add(start, plus, premium)
        for lesson in plus.lessons.all():
            lesson.access_plans.add(plus, premium)
        for lesson in premium.lessons.all():
            lesson.access_plans.add(premium)


def create_default_card(apps, schema_editor):
    CardSettings = apps.get_model("academy", "CardSettings")
    if not CardSettings.objects.exists():
        CardSettings.objects.create(
            card_number="4073 4200 8370 5412",
            card_owner="U*******X******",
        )


def normalize_course_plans(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")
    definitions = [
        (
            ("START",),
            "START",
            "Boshlang'ich AI video ta'limi. Video uchun g'oya topish, professional "
            "prompt yozish, AI yordamida video tayyorlash va mustaqil video darsliklar.",
            25000,
            1,
        ),
        (
            ("PLUS", "PRO"),
            "PLUS",
            "START tarifidagi barcha darslar va qo'shimcha: 3D trendi, kreditni tejash, "
            "kino tili, personaj izchilligi, serial videolar, algoritm va AI video orqali pul topish.",
            50000,
            2,
        ),
        (
            ("PREMIUM",),
            "PREMIUM",
            "START + PLUS tariflaridagi barcha imkoniyatlar, shaxsiy Telegram ta'limi, "
            "individual onlayn darslar, jonli savol-javob, promptlar va Instagram profil tahlili.",
            75000,
            3,
        ),
    ]
    for aliases, canonical_title, description, price, sort_order in definitions:
        matching = []
        for plan in CoursePlan.objects.all():
            title = plan.title.upper().replace("🚀", "").replace("⚡", "").replace("👑", "").replace("🥈", "").replace("🥉", "").strip()
            if title in aliases:
                matching.append(plan)
        if matching:
            canonical = next((plan for plan in matching if plan.title == canonical_title), matching[0])
            canonical.title = canonical_title
            canonical.description = description
            canonical.price = price
            canonical.sort_order = sort_order
            canonical.is_active = True
            canonical.save(update_fields=["title", "description", "price", "sort_order", "is_active"])
            for duplicate in matching:
                if duplicate.pk != canonical.pk:
                    duplicate.is_active = False
                    duplicate.save(update_fields=["is_active"])
        else:
            CoursePlan.objects.create(
                title=canonical_title,
                description=description,
                price=price,
                sort_order=sort_order,
                is_active=True,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0002_course_previews_and_default_plans"),
    ]

    operations = [
        migrations.AddField(
            model_name="telegramuser",
            name="active_plan",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="active_users", to="academy.courseplan"),
        ),
        migrations.AddField(
            model_name="telegramuser",
            name="active_until",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="telegramuser",
            name="balance",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="lesson",
            name="module",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="lesson",
            name="access_plans",
            field=models.ManyToManyField(blank=True, related_name="accessible_lessons", to="academy.courseplan"),
        ),
        migrations.AddField(
            model_name="payment",
            name="receipt_type",
            field=models.CharField(blank=True, max_length=10),
        ),
        migrations.CreateModel(
            name="CardSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("card_number", models.CharField(max_length=30)),
                ("card_owner", models.CharField(max_length=120)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="CourseChannel",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("chat_id", models.CharField(help_text="Masalan: -1001234567890", max_length=100)),
                ("name", models.CharField(max_length=120)),
                ("invite_expire_seconds", models.PositiveIntegerField(default=86400)),
                ("invite_member_limit", models.PositiveSmallIntegerField(default=1)),
                ("is_active", models.BooleanField(default=True)),
                ("plan", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="channel", to="academy.courseplan")),
            ],
        ),
        migrations.CreateModel(
            name="LiveLesson",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("starts_at", models.DateTimeField()),
                ("is_published", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="PremiumRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("service_type", models.CharField(max_length=120)),
                ("message", models.TextField()),
                ("status", models.CharField(choices=[("new", "Yangi"), ("in_progress", "Ko'rib chiqilmoqda"), ("done", "Bajarildi")], default="new", max_length=15)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="premium_requests", to="academy.telegramuser")),
            ],
        ),
        migrations.CreateModel(
            name="WalletTransaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("deposit", "Hamyon to'ldirish"), ("purchase", "Tarif xaridi"), ("refund", "Qaytarish")], max_length=12)),
                ("amount", models.PositiveIntegerField()),
                ("status", models.CharField(choices=[("pending", "Kutilmoqda"), ("completed", "Tugallangan"), ("rejected", "Rad etilgan")], default="pending", max_length=12)),
                ("receipt_file_id", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("payment", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="wallet_transaction", to="academy.payment")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="wallet_transactions", to="academy.telegramuser")),
            ],
        ),
        migrations.RunPython(upgrade_existing_plans, migrations.RunPython.noop),
        migrations.RunPython(create_default_card, migrations.RunPython.noop),
        migrations.RunPython(normalize_course_plans, migrations.RunPython.noop),
    ]
