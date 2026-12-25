from django.db import migrations


def publish_seeded_lessons(apps, schema_editor):
    Lesson = apps.get_model("academy", "Lesson")
    Lesson.objects.filter(telegram_file_id="", is_published=False).update(is_published=True)


class Migration(migrations.Migration):
    dependencies = [
        ("academy", "0007_seed_course_lessons"),
    ]

    operations = [
        migrations.RunPython(publish_seeded_lessons, migrations.RunPython.noop),
    ]
