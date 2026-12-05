
import uuid

from django.db import models
from django.conf import settings

from registrations.models import Registration


# ==========================================
# MODEL 14 : ATTENDANCE
# ==========================================

class Attendance(models.Model):

    registration = models.OneToOneField(
        Registration,
        on_delete=models.PROTECT,
        related_name="attendance"
    )

    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendance_checks"
    )

    checked_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-checked_at"]

    def __str__(self):
        return (
            f"{self.registration.full_name} - "
            f"{self.checked_at}"
        )


# ==========================================
# MODEL 15 : DOCUMENT
# ==========================================

class Document(models.Model):

    class DocumentType(models.TextChoices):
        RECEIPT = "RECEIPT", "Reçu de paiement"
        BADGE = "BADGE", "Badge participant"
        CERTIFICATE = "CERTIFICATE", "Attestation"

    registration = models.ForeignKey(
        Registration,
        on_delete=models.PROTECT,
        related_name="documents"
    )

    document_type = models.CharField(
        max_length=20,
        choices=DocumentType.choices
    )

    verification_code = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    generated_at = models.DateTimeField(
        auto_now_add=True
    )

    is_revoked = models.BooleanField(
        default=False
    )

    class Meta:
        ordering = ["-generated_at"]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "registration",
                    "document_type"
                ],
                name="unique_registration_document_type"
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_document_type_display()} - "
            f"{self.registration.full_name}"
        )


# ==========================================
# ATTESTATIONS HORS INSCRIPTION (RG-11)
# ==========================================

class Attestation(models.Model):
    """Communication et evaluateur : le beneficiaire peut ne pas etre inscrit."""

    class Kind(models.TextChoices):
        COMMUNICATION = "COMMUNICATION", "Communication"
        EVALUATOR = "EVALUATOR", "Évaluation scientifique"
        ORGANISATION = "ORGANISATION", "Comité d'organisation"
        VOLUNTEER = "VOLUNTEER", "Bénévolat"

    kind = models.CharField(max_length=20, choices=Kind.choices)

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.PROTECT,
        related_name="attestations"
    )

    email = models.EmailField()

    full_name = models.CharField(max_length=255)

    submission = models.ForeignKey(
        "submissions.Submission",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attestations"
    )

    verification_code = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    generated_at = models.DateTimeField(auto_now_add=True)

    is_revoked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-generated_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["event", "kind", "email", "submission"],
                name="unique_attestation_per_submission"
            ),
            models.UniqueConstraint(
                fields=["event", "kind", "email"],
                condition=models.Q(submission__isnull=True),
                name="unique_attestation_without_submission"
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} - {self.full_name}"
