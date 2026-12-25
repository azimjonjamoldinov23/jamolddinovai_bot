import django.db.models.deletion
from django.db import migrations, models


def create_platform_settings(apps, schema_editor):
    TelegramUser = apps.get_model("academy", "TelegramUser")
    ReferralSetting = apps.get_model("academy", "ReferralSetting")
    CoursePlan = apps.get_model("academy", "CoursePlan")
    Lesson = apps.get_model("academy", "Lesson")
    MediaAsset = apps.get_model("academy", "MediaAsset")

    ReferralSetting.objects.get_or_create(id=1, defaults={"percent": 10})

    for user in TelegramUser.objects.filter(referral_code=""):
        code = f"jai{user.telegram_id}"
        user.referral_code = code
        user.save(update_fields=["referral_code"])

    plus = CoursePlan.objects.filter(title__iexact="PLUS").first()
    premium = CoursePlan.objects.filter(title__iexact="PREMIUM").first()
    bonuses = [
        ("O‘z AI avataringiz", "O‘z rasmingizdan 3D multfilm avatar va u bilan video yaratish."),
        ("Blok uslubidagi 3D video", "Roblox'ga o‘xshash ko‘rinishdagi video va tayyor promptlardan foydalanish."),
    ]
    for index, (title, description) in enumerate(bonuses, start=1):
        lesson, _ = Lesson.objects.get_or_create(
            title=title,
            defaults={
                "plan": plus or premium,
                "description": description,
                "module": 6,
                "order": index,
                "is_published": False,
                "is_bonus": True,
            },
        )
        lesson.is_bonus = True
        lesson.save(update_fields=["is_bonus"])
        if plus:
            lesson.access_plans.add(plus)
        if premium:
            lesson.access_plans.add(premium)

    for key, title in [
        ("main", "JAMOLDDINOV.AI asosiy menyu"),
        ("course", "AI kurs"),
        ("start", "START tarifi"),
        ("plus", "PLUS tarifi"),
        ("premium", "PREMIUM tarifi"),
        ("video", "AI video buyurtma"),
        ("ads", "Reklama xizmatlari"),
        ("lessons", "Kurs darslari"),
        ("admin", "Admin panel"),
    ]:
        MediaAsset.objects.get_or_create(
            key=key,
            defaults={"title": title, "telegram_file_id": "", "is_active": True},
        )


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0008_publish_seeded_lesson_catalog"),
    ]

    operations = [
        migrations.AddField(
            model_name="lesson",
            name="is_bonus",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="telegramuser",
            name="referral_code",
            field=models.CharField(blank=True, max_length=32, unique=True),
        ),
        migrations.AddField(
            model_name="telegramuser",
            name="referred_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="referrals", to="academy.telegramuser"),
        ),
        migrations.CreateModel(
            name="AdOrder",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("package_name", models.CharField(max_length=100)),
                ("price", models.PositiveIntegerField()),
                ("details", models.TextField(blank=True)),
                ("receipt_file_id", models.CharField(blank=True, max_length=300)),
                ("receipt_type", models.CharField(blank=True, max_length=10)),
                ("status", models.CharField(choices=[("pending", "To‘lov tekshirilmoqda"), ("approved", "To‘lov tasdiqlangan"), ("working", "Bajarilmoqda"), ("done", "Tayyor"), ("rejected", "Rad etilgan")], default="pending", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ad_orders", to="academy.telegramuser")),
            ],
        ),
        migrations.CreateModel(
            name="MediaAsset",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.CharField(choices=[("main", "Asosiy menyu"), ("course", "AI kurs"), ("start", "START tarifi"), ("plus", "PLUS tarifi"), ("premium", "PREMIUM tarifi"), ("video", "AI video buyurtma"), ("ads", "Reklama"), ("lessons", "Kurs darslari"), ("admin", "Admin panel")], max_length=30, unique=True)),
                ("title", models.CharField(max_length=120)),
                ("telegram_file_id", models.CharField(blank=True, max_length=300)),
                ("is_active", models.BooleanField(default=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="ReferralEarning",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.PositiveIntegerField()),
                ("source", models.CharField(max_length=50)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("referrer", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="referral_earnings", to="academy.telegramuser")),
                ("referred_user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="generated_referral_earnings", to="academy.telegramuser")),
            ],
        ),
        migrations.CreateModel(
            name="ReferralSetting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("percent", models.PositiveSmallIntegerField(default=10)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="SupportMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("direction", models.CharField(choices=[("user", "Foydalanuvchi"), ("admin", "Admin")], max_length=10)),
                ("message_type", models.CharField(choices=[("text", "Matn"), ("photo", "Rasm"), ("video", "Video"), ("document", "Hujjat"), ("voice", "Ovoz")], max_length=10)),
                ("text", models.TextField(blank=True)),
                ("file_id", models.CharField(blank=True, max_length=300)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="support_messages", to="academy.telegramuser")),
            ],
        ),
        migrations.CreateModel(
            name="VideoOrder",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("duration_label", models.CharField(max_length=30)),
                ("seconds", models.PositiveIntegerField()),
                ("price", models.PositiveIntegerField()),
                ("receipt_file_id", models.CharField(blank=True, max_length=300)),
                ("receipt_type", models.CharField(blank=True, max_length=10)),
                ("brief", models.TextField(blank=True)),
                ("deliverable_file_id", models.CharField(blank=True, max_length=300)),
                ("status", models.CharField(choices=[("pending", "To‘lov tekshirilmoqda"), ("approved", "To‘lov tasdiqlangan"), ("working", "Bajarilmoqda"), ("done", "Tayyor"), ("rejected", "Rad etilgan")], default="pending", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="video_orders", to="academy.telegramuser")),
            ],
        ),
        migrations.RunPython(create_platform_settings, migrations.RunPython.noop),
    ]
