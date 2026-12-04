from django.core.management.base import BaseCommand

from events.models import Event
from programs.withdrawal_service import (
    process_event_registration_deadline,
)


class Command(BaseCommand):

    help = (
        "Send registration reminders and withdraw "
        "communications without a registered author."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
        )

        parser.add_argument(
            "--event-id",
            type=int,
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]

        events = Event.objects.filter(
            status=Event.Status.PUBLISHED
        )

        if options["event_id"]:
            events = events.filter(
                pk=options["event_id"]
            )

        totals = {
            "checked": 0,
            "maintained": 0,
            "reminders": 0,
            "withdrawn": 0,
        }

        self.stdout.write(
            "DRY RUN - No database changes"
            if dry_run
            else "Program registration automation"
        )

        for event_id in events.values_list(
            "pk", flat=True
        ):
            result = process_event_registration_deadline(
                event_id,
                dry_run=dry_run,
            )

            for key in totals:
                totals[key] += result[key]

            self.stdout.write(
                f"Event {event_id}: {result}"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"SUCCESS: {totals}"
            )
        )
