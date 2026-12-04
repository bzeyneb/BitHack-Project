from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from events.models import Event
from submissions.models import Submission
from registrations.models import Registration, Payment
from core.models import Notification, AuditLog

from .models import ProgramSettings
from .services import lock_program


def get_author_deadline(event):
    settings = ProgramSettings.objects.filter(
        event=event
    ).first()

    if settings and settings.author_registration_deadline:
        return settings.author_registration_deadline

    if event.start_date:
        return event.start_date - timedelta(days=15)

    return None


def has_registered_author(submission, deadline):
    author_emails = {
        email.strip().lower()
        for email in submission.authors.values_list(
            "email", flat=True
        )
        if email
    }

    if not author_emails:
        return False

    registrations = Registration.objects.filter(
        event_id=submission.event_id,
        payment_status=Registration.PaymentStatus.PAID,
        created_at__lte=deadline,
    ).exclude(
        category__name__in=["GUEST", "VOLUNTEER"]
    )

    for registration in registrations:
        if registration.email.strip().lower() not in author_emails:
            continue

        if registration.amount == 0:
            return True

        if Payment.objects.filter(
            registration=registration,
            status=Payment.Status.SUCCESS,
            confirmed_at__lte=deadline,
            amount=registration.amount,
        ).exists():
            return True

    return False


def notify_submission(submission, notification_type, title, message):
    recipients = {
        submission.submitted_by_id,
        submission.event.organizer_id,
    }

    Notification.objects.bulk_create([
        Notification(
            user_id=user_id,
            event_id=submission.event_id,
            type=notification_type,
            title=title,
            message=message,
        )
        for user_id in recipients
        if user_id
    ])


@transaction.atomic
def process_event_registration_deadline(
    event_id,
    *,
    dry_run=False,
):
    lock_program()

    event = Event.objects.select_for_update().get(
        pk=event_id
    )

    result = {
        "event_id": event.id,
        "checked": 0,
        "maintained": 0,
        "reminders": 0,
        "withdrawn": 0,
    }

    if event.status != Event.Status.PUBLISHED:
        return result

    deadline = get_author_deadline(event)

    if not deadline:
        return result

    now = timezone.now()

    reminder_start = deadline - timedelta(days=7)

    if now < reminder_start:
        return result

    submissions = Submission.objects.select_for_update().filter(
        event=event,
        decision=Submission.Decision.ACCEPTED,
        is_withdrawn=False,
    ).order_by("pk")

    for submission in submissions:
        result["checked"] += 1

        if has_registered_author(
            submission,
            min(now, deadline),
        ):
            result["maintained"] += 1
            continue

        if now < deadline:
            already_reminded = AuditLog.objects.filter(
                event=event,
                target_type="Submission",
                target_id=str(submission.pk),
                details__operation="AUTHOR_REGISTRATION_REMINDER",
                details__deadline=deadline.isoformat(),
            ).exists()

            if already_reminded:
                continue

            result["reminders"] += 1

            if dry_run:
                continue

            notify_submission(
                submission,
                "REMINDER",
                "Inscription obligatoire",
                (
                    f"La communication '{submission.title}' "
                    f"necessite au moins un auteur inscrit "
                    f"et en regle avant le "
                    f"{timezone.localtime(deadline):%d/%m/%Y %H:%M}."
                ),
            )

            AuditLog.objects.create(
                actor=None,
                event=event,
                action=AuditLog.Action.UPDATE,
                target_type="Submission",
                target_id=str(submission.pk),
                details={
                    "operation": "AUTHOR_REGISTRATION_REMINDER",
                    "deadline": deadline.isoformat(),
                    "automatic": True,
                },
            )

            continue

        result["withdrawn"] += 1

        if dry_run:
            continue

        submission.is_withdrawn = True

        submission.withdrawal_reason = (
            "Aucun auteur inscrit et en regle "
            "avant la date limite."
        )

        submission.withdrawn_at = now

        submission.save(update_fields=[
            "is_withdrawn",
            "withdrawal_reason",
            "withdrawn_at",
            "updated_at",
        ])

        notify_submission(
            submission,
            "SUBMISSION",
            "Communication retiree du programme",
            (
                f"La communication '{submission.title}' "
                "a ete retiree du programme scientifique "
                "faute d'inscription valide avant la date limite."
            ),
        )

        AuditLog.objects.create(
            actor=None,
            event=event,
            action=AuditLog.Action.UPDATE,
            target_type="Submission",
            target_id=str(submission.pk),
            details={
                "operation": "AUTOMATIC_WITHDRAWAL",
                "deadline": deadline.isoformat(),
                "reason": submission.withdrawal_reason,
                "automatic": True,
                "before": {"is_withdrawn": False},
                "after": {"is_withdrawn": True},
            },
        )

    return result
