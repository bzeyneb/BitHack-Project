"""Bonus : depot d'une version revisee apres « revision mineure »."""
from uuid import uuid4

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from core.models import AuditLog, Notification
from events.models import CommitteeMember, Event

from .anonymity_guard import analyze_anonymity
from .models import Submission, SubmissionRevision
from .pdf_security import sanitize_anonymous_pdf


def can_revise(submission):
    event = submission.event
    return bool(
        submission.decision == Submission.Decision.MINOR_REVISION
        and not submission.is_withdrawn
        and event.status == Event.Status.PUBLISHED
        and (not event.start_date or event.start_date > timezone.now())
    )


class RevisionSerializer(serializers.Serializer):
    original_file = serializers.FileField()
    anonymous_file = serializers.FileField()
    note = serializers.CharField(max_length=1000)

    def check_pdf(self, file):
        from .serializers import SubmissionCreateSerializer

        file = SubmissionCreateSerializer().validate_pdf(file)
        file.name = f"{uuid4().hex}.pdf"
        return file

    def validate_original_file(self, file):
        return self.check_pdf(file)

    def validate_anonymous_file(self, file):
        return self.check_pdf(file)

    def validate(self, attrs):
        authors = [
            {
                "full_name": a.full_name, "email": a.email,
                "institution": a.institution, "author_order": a.author_order,
            }
            for a in self.context["submission"].authors.select_related(
                "institution"
            ).order_by("author_order")
        ]
        report = analyze_anonymity(
            original_file=attrs["original_file"],
            anonymous_file=attrs["anonymous_file"],
            authors=authors,
        )
        if report["risk_level"] == "HIGH":
            raise serializers.ValidationError({
                "anonymous_file": [
                    f["message"] for f in report["findings"]
                    if f["severity"] == "HIGH"
                ]
            })
        attrs["anonymous_file"] = sanitize_anonymous_pdf(attrs["anonymous_file"])
        return attrs


@transaction.atomic
def submit_revision(*, submission_id, actor, data):
    """Nouvelle version ; la decision revient au president du comite."""
    submission = Submission.objects.select_for_update().get(
        pk=submission_id, submitted_by=actor
    )
    if not can_revise(submission):
        raise serializers.ValidationError(
            "Aucune version révisée n'est attendue pour cette communication."
        )
    SubmissionRevision.objects.create(
        submission=submission,
        version=submission.version,
        original_file=submission.original_file.name,
        anonymous_file=submission.anonymous_file.name,
        note=data["note"],
    )
    submission.original_file = data["original_file"]
    submission.anonymous_file = data["anonymous_file"]
    submission.version += 1
    submission.status = Submission.Status.REVIEWED
    submission.decision = Submission.Decision.PENDING
    submission.decided_by = None
    submission.decided_at = None
    submission.accepted_format = None
    submission.save()

    for member in CommitteeMember.objects.filter(
        event=submission.event,
        role=CommitteeMember.Role.PRESIDENT,
        invitation_status=CommitteeMember.InvitationStatus.ACCEPTED,
    ).select_related("user"):
        Notification.objects.create(
            user=member.user,
            event=submission.event,
            type=Notification.NotificationType.SUBMISSION,
            title="Version révisée reçue",
            message=(
                f"Version {submission.version} de « {submission.title} » : "
                "une nouvelle décision est attendue."
            ),
        )
    AuditLog.objects.create(
        actor=actor,
        event=submission.event,
        action=AuditLog.Action.SUBMIT,
        target_type="Submission",
        target_id=str(submission.pk),
        details={"revision": submission.version, "note": data["note"]},
    )
    return submission
