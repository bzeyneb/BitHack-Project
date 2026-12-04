
from django.utils import timezone
from django.db.models import Count, Q

from rest_framework.exceptions import APIException

from events.models import Event, CommitteeMember

from .models import Submission, ReviewAssignment

from .services import assign_reviewers


# ==========================================
# ELIGIBLE EVENTS
# ==========================================

def get_eligible_events(now=None):

    now = now or timezone.now()

    return Event.objects.filter(

        status=Event.Status.PUBLISHED,

        submission_deadline__isnull=False,

        submission_deadline__lt=now,

        review_deadline__isnull=False,

        review_deadline__gt=now

    ).order_by("submission_deadline", "id")


# ==========================================
# ELIGIBLE SUBMISSIONS
# ==========================================

def get_pending_submissions(event):

    return Submission.objects.filter(
        event=event,
        status__in=[
            Submission.Status.SUBMITTED,
            Submission.Status.UNDER_REVIEW
        ],
        decision=Submission.Decision.PENDING,
        is_withdrawn=False
    ).annotate(
        active_assignments=Count(
            "review_assignments",
            filter=~Q(
                review_assignments__status=(
                    ReviewAssignment.Status.CONFLICT
                )
            )
        )
    ).filter(
        active_assignments__lt=event.reviewers_per_paper
    ).order_by("submitted_at", "id")



# ==========================================
# SCIENTIFIC COMMITTEE PRESIDENT
# ==========================================

def get_event_president(event):

    return CommitteeMember.objects.filter(

        event=event,

        role=CommitteeMember.Role.PRESIDENT,

        invitation_status=(
            CommitteeMember.InvitationStatus.ACCEPTED
        ),

        user__is_active=True

    ).select_related("user").first()


# ==========================================
# AUTOMATIC BATCH ASSIGNMENT
# ==========================================

def run_batch_assignment(*, dry_run=False):

    now = timezone.now()

    events = list(
        get_eligible_events(now)
    )

    summary = {

        "dry_run": dry_run,

        "eligible_events": len(events),

        "pending_submissions": 0,

        "processed_submissions": 0,

        "successful_submissions": 0,

        "failed_submissions": 0,

        "skipped_submissions": 0,

        "total_assignments": 0,

        "events": [],

        "errors": []

    }

    for event in events:

        submissions = list(
            get_pending_submissions(event)
        )

        event_summary = {

            "event_id": event.id,

            "event_title": event.title,

            "pending": len(submissions),

            "successful": 0,

            "failed": 0,

            "skipped": 0,

            "assignments": 0

        }

        summary["pending_submissions"] += len(
            submissions
        )

        if not submissions:

            summary["events"].append(event_summary)

            continue

        president = get_event_president(event)

        # Missing scientific committee president
        if president is None:

            event_summary["skipped"] = len(
                submissions
            )

            summary["skipped_submissions"] += len(
                submissions
            )

            summary["errors"].append({

                "event_id": event.id,

                "reason": (
                    "Aucun président actif et accepté "
                    "pour cet événement."
                )

            })

            summary["events"].append(event_summary)

            continue

        # Dry run: no database modifications
        if dry_run:

            summary["events"].append(event_summary)

            continue

        # Process submissions independently
        for submission in submissions:

            summary["processed_submissions"] += 1

            try:

                assignments = assign_reviewers(

                    submission_id=submission.id,

                    actor=president.user

                )

            except APIException as exc:

                summary["failed_submissions"] += 1

                event_summary["failed"] += 1

                summary["errors"].append({

                    "event_id": event.id,

                    "submission_id": submission.id,

                    "reference": str(
                        submission.reference
                    ),

                    "reason": str(exc.detail)

                })

                continue

            assignment_count = len(assignments)

            summary["successful_submissions"] += 1

            summary["total_assignments"] += (
                assignment_count
            )

            event_summary["successful"] += 1

            event_summary["assignments"] += (
                assignment_count
            )

        summary["events"].append(event_summary)

    return summary
