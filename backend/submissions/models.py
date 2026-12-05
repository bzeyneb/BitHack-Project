
import uuid

from django.db import models
from django.conf import settings
from django.db.models import Q
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
    FileExtensionValidator,
)

from accounts.models import Institution
from events.models import Event, Theme, CommitteeMember


# ==========================================
# MODEL 7 : SUBMISSION
# ==========================================

class Submission(models.Model):

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Soumise"
        UNDER_REVIEW = "UNDER_REVIEW", "En évaluation"
        REVIEWED = "REVIEWED", "Évaluée"
        DECIDED = "DECIDED", "Décision rendue"

    class Decision(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        REJECTED = "REJECTED", "Refusée"
        MINOR_REVISION = "MINOR_REVISION", "Révision mineure"

    class Language(models.TextChoices):
        FR = "FR", "Français"
        EN = "EN", "Anglais"
        AR = "AR", "Arabe"

    class PresentationFormat(models.TextChoices):
        ORAL = "ORAL", "Communication orale"
        POSTER = "POSTER", "Poster"

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
        default=Language.FR
    )

    preferred_format = models.CharField(
        max_length=10,
        choices=PresentationFormat.choices,
        default=PresentationFormat.ORAL
    )

    accepted_format = models.CharField(
        max_length=10,
        choices=PresentationFormat.choices,
        null=True,
        blank=True
    )

    is_withdrawn = models.BooleanField(
        default=False,
        db_index=True
    )

    withdrawn_at = models.DateTimeField(
        null=True,
        blank=True
    )

    withdrawal_reason = models.TextField(
        blank=True,
        default=""
    )
    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="submissions"
    )

    theme = models.ForeignKey(
        Theme,
        on_delete=models.PROTECT,
        related_name="submissions"
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submissions"
    )

    title = models.CharField(max_length=500)

    abstract = models.TextField()

    keywords = models.TextField()

    original_file = models.FileField(
        upload_to="submissions/original/",
        validators=[FileExtensionValidator(["pdf"])]
    )

    anonymous_file = models.FileField(
        upload_to="submissions/anonymous/",
        validators=[FileExtensionValidator(["pdf"])]
    )

    version = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
        db_index=True
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
        default=Decision.PENDING
    )

    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="submission_decisions"
    )

    decided_at = models.DateTimeField(
        null=True,
        blank=True
    )

    submitted_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-submitted_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(version__gte=1),
                name="submission_valid_version"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        decision="PENDING",
                        decided_by__isnull=True,
                        decided_at__isnull=True
                    )
                    |
                    Q(
                        decision__in=[
                            "ACCEPTED",
                            "REJECTED",
                            "MINOR_REVISION"
                        ],
                        decided_by__isnull=False,
                        decided_at__isnull=False
                    )
                ),
                name="submission_valid_decision"
            ),
        ]

        indexes = [
            models.Index(
                fields=["event", "status"]
            ),
        ]

    def __str__(self):
        return f"{self.reference} - {self.title}"


# ==========================================
# MODEL 8 : SUBMISSION AUTHOR
# ==========================================

class SubmissionAuthor(models.Model):

    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="authors"
    )

    full_name = models.CharField(
        max_length=255
    )

    email = models.EmailField()

    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        related_name="submission_authors"
    )

    author_order = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    class Meta:
        ordering = ["author_order"]

        constraints = [
            models.UniqueConstraint(
                fields=["submission", "email"],
                name="unique_submission_author_email"
            ),
            models.UniqueConstraint(
                fields=["submission", "author_order"],
                name="unique_submission_author_order"
            ),
            models.CheckConstraint(
                condition=Q(author_order__gte=1),
                name="submission_author_positive_order"
            ),
        ]

    def __str__(self):
        return self.full_name


# ==========================================
# MODEL 9 : REVIEW ASSIGNMENT
# ==========================================

class ReviewAssignment(models.Model):

    class Status(models.TextChoices):
        ASSIGNED = "ASSIGNED", "Affectee"
        IN_PROGRESS = "IN_PROGRESS", "En cours"
        COMPLETED = "COMPLETED", "Terminee"
        CONFLICT = "CONFLICT", "Conflit d'interet"

    conflict_reason = models.TextField(
        blank=True,
        default=""
    )

    conflict_declared_at = models.DateTimeField(
        null=True,
        blank=True
    )

    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="review_assignments"
    )

    reviewer = models.ForeignKey(
        CommitteeMember,
        on_delete=models.PROTECT,
        related_name="review_assignments"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ASSIGNED,
        db_index=True
    )

    assigned_at = models.DateTimeField(
        auto_now_add=True
    )

    deadline = models.DateTimeField()

    last_reminder_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        ordering = ["-assigned_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["submission", "reviewer"],
                name="unique_submission_reviewer"
            ),
        ]

        indexes = [
            models.Index(
                fields=["reviewer", "status"]
            ),
        ]

    def __str__(self):
        return f"{self.submission.reference} - {self.reviewer_id}"


# ==========================================
# MODEL 10 : REVIEW
# ==========================================

class Review(models.Model):

    class Recommendation(models.TextChoices):
        ACCEPT_ORAL = "ACCEPT_ORAL", "Acceptation orale"
        ACCEPT_POSTER = "ACCEPT_POSTER", "Acceptation poster"
        MINOR_REVISION = "MINOR_REVISION", "Révision mineure"
        REJECT = "REJECT", "Refus"

    recommendation = models.CharField(
        max_length=20,
        choices=Recommendation.choices,
        null=True,
        blank=True
    )

    assignment = models.OneToOneField(
        ReviewAssignment,
        on_delete=models.CASCADE,
        related_name="review"
    )

    scores = models.JSONField(
        default=dict
    )

    global_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100)
        ]
    )

    author_comment = models.TextField()

    confidential_comment = models.TextField(
        blank=True
    )

    submitted_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-submitted_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(
                    global_score__gte=0,
                    global_score__lte=100
                ),
                name="review_valid_global_score"
            ),
        ]

    def __str__(self):
        return f"Review {self.assignment_id}"


class SubmissionRevision(models.Model):
    """Version remplacee par une version revisee : fichiers conserves."""

    submission = models.ForeignKey(
        Submission, on_delete=models.CASCADE, related_name="revisions"
    )
    version = models.PositiveIntegerField()
    original_file = models.CharField(max_length=255)
    anonymous_file = models.CharField(max_length=255)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["version"]
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "version"], name="unique_submission_revision"
            ),
        ]
