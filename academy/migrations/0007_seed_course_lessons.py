from django.db import migrations


START_LESSONS = [
    (1, 1, "1.1 AI video nima?", "AI video texnologiyasi, imkoniyatlari va asosiy generatsiya jarayoni."),
    (1, 3, "1.3 Gemini va Flow: umumiy tushuncha", "Gemini va Google Flow vositalari bilan ishlashning asoslari."),
    (1, 4, "1.4 AI Pro obunasi", "AI Pro obunasi, mavjud vositalar va ishlash talablari."),
    (2, 1, "2.1 G‘oya topish", "AI video uchun kreativ g‘oya va kontent mavzusini tanlash."),
    (2, 2, "2.2 Ssenariy yozish", "Videoga mos ssenariy, kadrlar ketma-ketligi va hikoya tuzilmasi."),
    (2, 4, "2.4 Ssenariydan professional prompt", "Ssenariy asosida aniq, professional va ta’sirli prompt yozish."),
    (3, 1, "3.1 Premium rasm yaratish", "Premium sifatli rasm va kadrlar uchun promptlar yaratish."),
    (4, 1, "4.1 Oddiy video generatsiya", "Oddiy AI video yaratishning asosiy bosqichlari."),
    (4, 3, "4.3 Xatolarni tuzatish", "Generatsiyadagi nosozlik, artefakt va sifat xatolarini tuzatish."),
    (5, 1, "5.1 Montaj", "Tayyor AI videoni montaj qilish, formatlash va yakunlash."),
]

PLUS_EXTRA_LESSONS = [
    (0, 1, "0.1 Kurs qanday o'tadi", "Kurs strukturasini, darslar ketma-ketligini va amaliy jarayonni o'rganish."),
    (1, 2, "1.2 Pixar 3D trendi", "Pixar uslubidagi 3D AI video trendini yaratish."),
    (1, 5, "1.5 Kreditni tejash", "AI generatsiya kreditlarini samarali boshqarish va tejash."),
    (2, 3, "2.3 Kino tili", "Kadr, kamera, yorug'lik, burchak va kino tili asoslari."),
    (3, 2, "3.2 Personajni bir xil saqlash", "Personaj qiyofasi va elementlarini bir xil saqlash usullari."),
    (4, 2, "4.2 Uzunroq videolar", "Uzun va uzluksiz AI videolar yaratish texnikalari."),
    (4, 4, "4.4 Serial videolar", "Seriyali va personaj izchilligini saqlaydigan videolar."),
    (5, 2, "5.2 Joylash va algoritm", "Videoni platformaga joylash va algoritm asoslari."),
    (5, 3, "5.3 AI video bilan pul topish", "AI video xizmatlari va kontent orqali daromad yo'llari."),
    (5, 4, "5.4 Yakuniy loyiha", "Kursning yakuniy amaliy loyihasini tayyorlash."),
]


def seed_lessons(apps, schema_editor):
    CoursePlan = apps.get_model("academy", "CoursePlan")
    Lesson = apps.get_model("academy", "Lesson")

    plans = {plan.title.upper(): plan for plan in CoursePlan.objects.all()}
    start = plans.get("START")
    plus = plans.get("PLUS")
    premium = plans.get("PREMIUM")
    if not (start and plus and premium):
        return

    for module, order, title, description in START_LESSONS:
        lesson, created = Lesson.objects.get_or_create(
            title=title,
            defaults={
                "plan": start,
                "description": description,
                "module": module,
                "order": order,
                "is_published": False,
            },
        )
        lesson.access_plans.set([start, plus, premium])

    for module, order, title, description in PLUS_EXTRA_LESSONS:
        lesson, created = Lesson.objects.get_or_create(
            title=title,
            defaults={
                "plan": plus,
                "description": description,
                "module": module,
                "order": order,
                "is_published": False,
            },
        )
        lesson.access_plans.set([plus, premium])


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0006_remove_duplicate_emoji_plans"),
    ]

    operations = [
        migrations.RunPython(seed_lessons, migrations.RunPython.noop),
    ]
