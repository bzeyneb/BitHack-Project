
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from accounts.models import Institution
from events.models import Event, Theme


User = get_user_model()


class Command(BaseCommand):

    help = "Create demonstration data for M3"

    @transaction.atomic
    def handle(self, *args, **options):

        now = timezone.now()

        # 1. Create institutions
        university, _ = Institution.objects.get_or_create(
            name="Université Badji Mokhtar Annaba",
            type=Institution.InstitutionType.UNIVERSITY,
            defaults={"country": "Algérie"}
        )

        external_university, _ = Institution.objects.get_or_create(
            name="Université de Nouakchott",
            type=Institution.InstitutionType.EXTERNAL,
            defaults={"country": "Mauritanie"}
        )

        # 2. Create demo organizer
        organizer, created = User.objects.get_or_create(
            username="m3_demo_organizer",
            defaults={
                "first_name": "Demo",
                "last_name": "Organizer",
                "email": "organizer@example.com",
            }
        )

        if created:
            organizer.set_unusable_password()
            organizer.save()

        # 3. Create published scientific event
        event, _ = Event.objects.get_or_create(
            slug="m3-demo-icai-2026",
            defaults={
                "title": (
                    "International Conference on "
                    "Artificial Intelligence & Cybersecurity"
                ),
                "event_type": Event.EventType.CONFERENCE,
                "organizer": organizer,
                "institution": university,
                "description": (
                    "International scientific conference "
                    "dedicated to AI and cybersecurity."
                ),
                "objectives": (
                    "Promote research and scientific collaboration."
                ),
                "location": "Annaba, Algérie",
                "start_date": now + timedelta(days=17),
                "end_date": now + timedelta(days=19),
                "status": Event.Status.PUBLISHED,
                "published_at": now,
                "submission_start": now - timedelta(days=1),
                "submission_deadline": now + timedelta(days=7),
                "review_deadline": now + timedelta(days=12),
                "notification_date": now + timedelta(days=14),
                "reviewers_per_paper": 2,
                "submission_instructions": (
                    "Submit an original PDF and an anonymized PDF."
                ),
                "review_criteria": [
                    {"name": "Originalité", "weight": 25},
                    {"name": "Qualité scientifique", "weight": 25},
                    {"name": "Méthodologie", "weight": 20},
                    {"name": "Pertinence", "weight": 15},
                    {"name": "Clarté", "weight": 15},
                ],
            }
        )

        # 4. Create scientific themes
        themes = [
            "Artificial Intelligence",
            "Cybersecurity",
            "Data Science",
            "Cloud Computing & IoT",
        ]

        for name in themes:

            theme, _ = Theme.objects.get_or_create(
                event=event,
                name=name
            )

            self.stdout.write(
                f"Theme: {theme.id} - {theme.name}"
            )

        # 5. Display generated identifiers
        self.stdout.write(
            self.style.SUCCESS(
                "\nM3 demo data created successfully!"
            )
        )

        self.stdout.write(f"Event ID: {event.id}")
        self.stdout.write(f"Event: {event.title}")
        self.stdout.write(f"Status: {event.status}")
        self.stdout.write(f"UBMA ID: {university.id}")
        self.stdout.write(
            f"External institution ID: {external_university.id}"
        )
