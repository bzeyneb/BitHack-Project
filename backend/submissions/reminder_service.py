
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.db.models import Q, F

from events.models import Event, CommitteeMember

from core.models import Notification, AuditLog

from .models import Submission, ReviewAssignment


# ==========================================
# REVIEWER REMINDER CONFIGURATION
# ==========================================

REMINDER_BEFORE_DEADLINE_HOURS = 48

REMINDER_INTERVAL_HOURS = 24


# ==========================================
# ELIGIBLE REVIEW ASSIGNMENTS
# ==========================================

def get_reminder_candidates(now):

    reminder_limit = now + timedelta(
        hours=REMINDER_BEFORE_DEADLINE_HOURS
    )

    cooldown_limit = now - timedelta(
        hours=REMINDER_INTERVAL_HOURS
    )

    return ReviewAssignment.objects.filter(

        status__in=[
            ReviewAssignment.Status.ASSIGNED,
            ReviewAssignment.Status.IN_PROGRESS
        ],

        submission__status=(
            Submission.Status.UNDER_REVIEW
        ),

        submission__event__status=(
            Event.Status.PUBLISHED
        ),

        reviewer__role=(
            CommitteeMember.Role.REVIEWER
        ),

        reviewer__invitation_status=(
            CommitteeMember.InvitationStatus.ACCEPTED
        ),

        reviewer__user__is_active=True,

        reviewer__event_id=F("submission__event_id"),

        deadline__lte=reminder_limit

    ).filter(

        Q(last_reminder_at__isnull=True)
        |
        Q(last_reminder_at__lte=cooldown_limit)

    )


# ==========================================
# SEND ONE REVIEWER REMINDER
# ==========================================

@transaction.atomic
def send_assignment_reminder(*, assignment_id):

    now = timezone.now()

    assignment_info = ReviewAssignment.objects.filter(
        pk=assignment_id
    ).values(
        "submission_id",
        "submission__event_id"
    ).first()

    if assignment_info is None:

        return "SKIPPED"

    # Preserve the same locking order as review services
    event = Event.objects.select_for_update().get(
        pk=assignment_info["submission__event_id"]
    )

    submission = Submission.objects.select_for_update().get(
        pk=assignment_info["submission_id"],
        event=event
    )

    assignment = (
        ReviewAssignment.objects
        .select_for_update()
        .filter(
            pk=assignment_id,
            submission=submission
        )
        .first()
    )

    if assignment is None:

        return "SKIPPED"

    # Recheck eligibility after acquiring locks
    is_eligible = get_reminder_candidates(now).filter(
        pk=assignment.id
    ).exists()

    if not is_eligible:

        return "SKIPPED"

    # Determine reminder type
    if assignment.deadline <= now:

        reminder_type = "OVERDUE"

        title = "Évaluation scientifique en retard"

        message = (
            "La date limite de votre évaluation "
            "scientifique est dépassée. "
            "Veuillez contacter le président du comité."
        )

    else:

        reminder_type = "UPCOMING"

        remaining_hours = max(
            1,
            int(
                (assignment.deadline - now)
                .total_seconds() / 3600
            )
        )

        title = "Rappel : évaluation scientifique"

        message = (
            "Votre évaluation scientifique doit être "
            f"terminée dans environ {remaining_hours} heure(s). "
            "Veuillez consulter votre espace d'évaluation."
        )

    # Create internal notification
    Notification.objects.create(

        user=assignment.reviewer.user,

        event=event,

        type=Notification.NotificationType.REMINDER,

        title=title,

        message=message

    )

    # Save reminder timestamp
    assignment.last_reminder_at = now

    assignment.save(
        update_fields=["last_reminder_at"]
    )

    # Record system action
    AuditLog.objects.create(

        actor=None,

        event=event,

        action=AuditLog.Action.CREATE,

        target_type="ReviewReminder",

        target_id=str(assignment.id),

        details={

            "assignment_id": assignment.id,

            "reminder_type": reminder_type,

            "deadline": assignment.deadline.isoformat(),

            "sent_at": now.isoformat(),

            "source": "AUTOMATIC_REMINDER_SERVICE"

        }

    )

    return reminder_type


# ==========================================
# PROCESS ALL REVIEWER REMINDERS
# ==========================================

def send_reviewer_reminders():

    now = timezone.now()

    candidate_ids = list(

        get_reminder_candidates(now)

        .order_by("deadline", "id")

        .values_list("id", flat=True)

    )

    summary = {

        "candidates": len(candidate_ids),

        "upcoming": 0,

        "overdue": 0,

        "skipped": 0,

        "sent": 0

    }

    for assignment_id in candidate_ids:

        result = send_assignment_reminder(
            assignment_id=assignment_id
        )

        if result == "UPCOMING":

            summary["upcoming"] += 1
            summary["sent"] += 1

        elif result == "OVERDUE":

            summary["overdue"] += 1
            summary["sent"] += 1

        else:

            summary["skipped"] += 1

    return summary
