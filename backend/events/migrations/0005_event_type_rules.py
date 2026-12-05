from django.db import migrations

# code, portee, delai minimal (jours), monte au rectorat
RULES = [
    ("INTL_CONFERENCE", "INTERNATIONAL", 90, True),
    ("INTL_COLLOQUIUM", "INTERNATIONAL", 90, True),
    ("NATIONAL_CONFERENCE", "NATIONAL", 60, True),
    ("NAT_COLLOQUIUM", "NATIONAL", 60, True),
    ("INTL_SCHOOL", "INTERNATIONAL", 90, True),
    ("NATIONAL_SCHOOL", "NATIONAL", 60, True),
    ("STUDY_DAY", "LOCAL", 30, False),
    ("SEMINAR", "LOCAL", 30, False),
    ("WORKSHOP", "LOCAL", 30, False),
    ("DOCTORAL_DAY", "LOCAL", 30, False),
    ("ROUND_TABLE", "LOCAL", 30, False),
]


def load(apps, schema_editor):
    Rule = apps.get_model("events", "EventTypeRule")
    for code, scope, min_days, rectorate in RULES:
        Rule.objects.get_or_create(
            code=code,
            defaults={
                "scope": scope,
                "min_days": min_days,
                "reaches_rectorate": rectorate,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0004_eventtyperule_alter_event_event_type_and_more"),
    ]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
