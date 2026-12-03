
from django.core.management.base import BaseCommand
from django.utils import timezone

from submissions.reminder_service import (
    get_reminder_candidates,
    send_reviewer_reminders
)


class Command(BaseCommand):

    help = (
        "Envoie les rappels automatiques "
        "aux évaluateurs scientifiques."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help=(
                "Affiche les rappels éligibles "
                "sans envoyer de notification."
            )
        )

    def handle(self, *args, **options):

        now = timezone.now()

        self.stdout.write(
            "======================================"
        )

        self.stdout.write(
            "SCIENTIFIC REVIEW REMINDER ENGINE"
        )

        self.stdout.write(
            f"Execution time: {now.isoformat()}"
        )

        self.stdout.write(
            "======================================"
        )

        # Preview mode: no database writes
        if options["dry_run"]:

            candidates = get_reminder_candidates(now)

            upcoming = candidates.filter(
                deadline__gt=now
            ).count()

            overdue = candidates.filter(
                deadline__lte=now
            ).count()

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN - No notifications sent."
                )
            )

            self.stdout.write(
                f"Eligible assignments: {upcoming + overdue}"
            )

            self.stdout.write(
                f"Upcoming reminders: {upcoming}"
            )

            self.stdout.write(
                f"Overdue reminders: {overdue}"
            )

            return

        # Real execution
        summary = send_reviewer_reminders()

        self.stdout.write(
            f"Candidates: {summary['candidates']}"
        )

        self.stdout.write(
            f"Upcoming reminders: {summary['upcoming']}"
        )

        self.stdout.write(
            f"Overdue reminders: {summary['overdue']}"
        )

        self.stdout.write(
            f"Skipped assignments: {summary['skipped']}"
        )

        self.stdout.write(
            f"Total notifications sent: {summary['sent']}"
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Reminder processing completed successfully!"
            )
        )
