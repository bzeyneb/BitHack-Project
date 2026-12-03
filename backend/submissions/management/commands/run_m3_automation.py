
from django.core.management.base import (
    BaseCommand,
    CommandError
)

from django.utils import timezone

from submissions.batch_assignment import (
    run_batch_assignment
)

from submissions.reminder_service import (
    get_reminder_candidates,
    send_reviewer_reminders
)


class Command(BaseCommand):

    help = (
        "Exécute les tâches automatiques du module M3 : "
        "affectation des communications et rappels."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulation sans modification des données."
        )

    def handle(self, *args, **options):

        dry_run = options["dry_run"]

        started_at = timezone.now()

        self.stdout.write(
            "=========================================="
        )

        self.stdout.write(
            "M3 SCIENTIFIC WORKFLOW AUTOMATION ENGINE"
        )

        self.stdout.write(
            f"Started at: {started_at.isoformat()}"
        )

        self.stdout.write(
            f"Mode: {'DRY RUN' if dry_run else 'PRODUCTION'}"
        )

        self.stdout.write(
            "=========================================="
        )

        # ======================================
        # PHASE 1 - AUTOMATIC ASSIGNMENT
        # ======================================

        self.stdout.write(
            self.style.HTTP_INFO(
                "PHASE 1 - AUTOMATIC REVIEWER ASSIGNMENT"
            )
        )

        assignment_summary = run_batch_assignment(
            dry_run=dry_run
        )

        self.stdout.write(
            f"Eligible events: "
            f"{assignment_summary['eligible_events']}"
        )

        self.stdout.write(
            f"Pending submissions: "
            f"{assignment_summary['pending_submissions']}"
        )

        self.stdout.write(
            f"Successful submissions: "
            f"{assignment_summary['successful_submissions']}"
        )

        self.stdout.write(
            f"Failed submissions: "
            f"{assignment_summary['failed_submissions']}"
        )

        self.stdout.write(
            f"Skipped submissions: "
            f"{assignment_summary['skipped_submissions']}"
        )

        self.stdout.write(
            f"Total assignments: "
            f"{assignment_summary['total_assignments']}"
        )

        for error in assignment_summary["errors"]:

            self.stderr.write(
                self.style.WARNING(
                    f"Assignment warning: {error}"
                )
            )

        # ======================================
        # PHASE 2 - AUTOMATIC REMINDERS
        # ======================================

        self.stdout.write(
            "------------------------------------------"
        )

        self.stdout.write(
            self.style.HTTP_INFO(
                "PHASE 2 - AUTOMATIC REVIEWER REMINDERS"
            )
        )

        if dry_run:

            now = timezone.now()

            candidates = get_reminder_candidates(now)

            upcoming = candidates.filter(
                deadline__gt=now
            ).count()

            overdue = candidates.filter(
                deadline__lte=now
            ).count()

            reminder_summary = {

                "candidates": upcoming + overdue,

                "upcoming": upcoming,

                "overdue": overdue,

                "skipped": 0,

                "sent": 0

            }

        else:

            reminder_summary = send_reviewer_reminders()

        self.stdout.write(
            f"Eligible reminders: "
            f"{reminder_summary['candidates']}"
        )

        self.stdout.write(
            f"Upcoming reminders: "
            f"{reminder_summary['upcoming']}"
        )

        self.stdout.write(
            f"Overdue reminders: "
            f"{reminder_summary['overdue']}"
        )

        self.stdout.write(
            f"Skipped reminders: "
            f"{reminder_summary['skipped']}"
        )

        self.stdout.write(
            f"Notifications sent: "
            f"{reminder_summary['sent']}"
        )

        # ======================================
        # FINAL EXECUTION SUMMARY
        # ======================================

        finished_at = timezone.now()

        duration = (
            finished_at - started_at
        ).total_seconds()

        self.stdout.write(
            "=========================================="
        )

        self.stdout.write("FINAL EXECUTION SUMMARY")

        self.stdout.write(
            f"Assignments: "
            f"{assignment_summary['total_assignments']}"
        )

        self.stdout.write(
            f"Reminders sent: "
            f"{reminder_summary['sent']}"
        )

        self.stdout.write(
            f"Execution duration: {duration:.3f}s"
        )

        if dry_run:

            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN - No database modifications."
                )
            )

        if assignment_summary["errors"]:

            raise CommandError(
                "Automation completed with assignment warnings."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "M3 automation completed successfully!"
            )
        )
