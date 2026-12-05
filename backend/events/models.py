
import uuid
from datetime import timedelta

from django.db import models
from django.conf import settings
from django.db.models import Q, F
from django.core.validators import MinValueValidator
from django.utils import timezone

from accounts.models import Institution


# ==========================================
# MODEL 3 : EVENT
# ==========================================

class Event(models.Model):

    class EventType(models.TextChoices):
        CONFERENCE = "CONFERENCE", "Conférence"
        NATIONAL = "NATIONAL_CONFERENCE", "Conférence nationale"
        INTERNATIONAL = "INTL_CONFERENCE", "Conférence internationale"
        COLLOQUIUM = "COLLOQUIUM", "Colloque"
        SEMINAR = "SEMINAR", "Séminaire"
        WORKSHOP = "WORKSHOP", "Atelier"
        CONGRESS = "CONGRESS", "Congrès"
        STUDY_DAY = "STUDY_DAY", "Journée d'étude"
        OTHER = "OTHER", "Autre"

        # Nouveaux types - CDC V2
        NATIONAL_COLLOQUIUM = "NATIONAL_COLLOQUIUM", "Colloque national"
        INTL_COLLOQUIUM = "INTL_COLLOQUIUM", "Colloque international"
        THEMATIC_SCHOOL = "THEMATIC_SCHOOL", "École thématique ou école d'été"
        DOCTORAL_DAY = "DOCTORAL_DAY", "Journée doctorale"
        ROUND_TABLE = "ROUND_TABLE", "Table ronde ou conférence-débat"

    class Scope(models.TextChoices):
        LOCAL = "LOCAL", "Locale"
        NATIONAL = "NATIONAL", "Nationale"
        INTERNATIONAL = "INTERNATIONAL", "Internationale"

    class Format(models.TextChoices):
        IN_PERSON = "IN_PERSON", "Présentiel"
        HYBRID = "HYBRID", "Hybride"
        ONLINE = "ONLINE", "En ligne"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PENDING_N1 = "PENDING_N1", "En attente N1"
        PENDING_N4 = "PENDING_N4", "En attente N4"
        PENDING_N2 = "PENDING_N2", "En attente N2"
        PENDING_N3 = "PENDING_N3", "En attente N3"
        PUBLISHED = "PUBLISHED", "Publié"
        COMPLETED = "COMPLETED", "Terminé"
        CANCELLED = "CANCELLED", "Annulé"

    title = models.CharField(max_length=255)

    slug = models.SlugField(
        max_length=280,
        unique=True
    )

    event_type = models.CharField(
        max_length=20,
        choices=EventType.choices
    )

    # Portée de la manifestation
    scope = models.CharField(
        max_length=20,
        choices=Scope.choices,
        blank=True,
        default=""
    )

    # Format de la manifestation
    format = models.CharField(
        max_length=20,
        choices=Format.choices,
        default=Format.IN_PERSON
    )

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organized_events"
    )

    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        related_name="events"
    )

    description = models.TextField(blank=True)

    objectives = models.TextField(blank=True)

    location = models.CharField(
        max_length=255,
        blank=True
    )

    start_date = models.DateTimeField(
        null=True,
        blank=True
    )

    end_date = models.DateTimeField(
        null=True,
        blank=True
    )

    estimated_budget = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)]
    )

    approved_budget = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )

    budget_code = models.CharField(
        max_length=100,
        blank=True,
        default=""
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True
    )

    submission_start = models.DateTimeField(
        null=True,
        blank=True
    )

    submission_deadline = models.DateTimeField(
        null=True,
        blank=True
    )

    review_deadline = models.DateTimeField(
        null=True,
        blank=True
    )

    notification_date = models.DateTimeField(
        null=True,
        blank=True
    )

    submission_instructions = models.TextField(
        blank=True
    )

    reviewers_per_paper = models.PositiveIntegerField(
        default=2,
        validators=[MinValueValidator(1)]
    )

    review_criteria = models.JSONField(
        default=list,
        blank=True
    )

    submitted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="event_valid_dates"
            ),

            models.CheckConstraint(
                condition=Q(estimated_budget__gte=0),
                name="event_positive_estimated_budget"
            ),

            models.CheckConstraint(
                condition=Q(approved_budget__gte=0),
                name="event_positive_approved_budget"
            ),

            models.CheckConstraint(
                condition=Q(reviewers_per_paper__gte=1),
                name="event_minimum_reviewers"
            ),

            models.CheckConstraint(
                condition=Q(
                    submission_deadline__gte=F("submission_start")
                ),
                name="event_valid_submission_dates"
            ),

            models.CheckConstraint(
                condition=Q(
                    review_deadline__gte=F("submission_deadline")
                ),
                name="event_valid_review_deadline"
            ),

            models.CheckConstraint(
                condition=Q(
                    notification_date__gte=F("review_deadline")
                ),
                name="event_valid_notification_date"
            ),
        ]

    def __str__(self):
        return self.title


# ==========================================
# MODEL 4 : VALIDATION
# ==========================================

class Validation(models.Model):

    class Level(models.TextChoices):
        N1 = "N1", "Département"
        N4 = "N4", "Laboratoire"
        N2 = "N2", "Faculté"
        N3 = "N3", "Rectorat"

    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Approuvé"
        REJECTED = "REJECTED", "Refusé"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="validations"
    )

    validator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="event_validations"
    )

    level = models.CharField(
        max_length=2,
        choices=Level.choices
    )

    decision = models.CharField(
        max_length=10,
        choices=Decision.choices
    )

    comment = models.TextField(blank=True)

    allocated_resources = models.TextField(
        blank=True
    )

    allocated_budget = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )

    budget_code = models.CharField(
        max_length=100,
        blank=True,
        default=""
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(decision="APPROVED") |
                    (
                        Q(decision="REJECTED") &
                        ~Q(comment="")
                    )
                ),
                name="validation_rejection_requires_comment"
            ),

            models.CheckConstraint(
                condition=Q(allocated_budget__gte=0),
                name="validation_positive_budget"
            ),
        ]

    def __str__(self):
        return f"{self.event.title} - {self.level} - {self.decision}"


# ==========================================
# MODEL 5 : COMMITTEE MEMBER
# ==========================================

class CommitteeMember(models.Model):

    class Role(models.TextChoices):
        PRESIDENT = "PRESIDENT", "Président"
        REVIEWER = "REVIEWER", "Évaluateur"

    class InvitationStatus(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        DECLINED = "DECLINED", "Refusée"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="committee_members"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="committee_memberships"
    )

    affiliation = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        related_name="committee_members"
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.REVIEWER
    )

    expertise = models.TextField(
        blank=True
    )

    invitation_status = models.CharField(
        max_length=10,
        choices=InvitationStatus.choices,
        default=InvitationStatus.PENDING
    )

    invited_at = models.DateTimeField(
        auto_now_add=True
    )

    accepted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"],
                name="unique_event_committee_member"
            ),

            models.UniqueConstraint(
                fields=["event"],
                condition=Q(role="PRESIDENT"),
                name="unique_event_president"
            ),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.role}"


# ==========================================
# MODEL 6 : THEME
# ==========================================

class Theme(models.Model):

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="themes"
    )

    name = models.CharField(
        max_length=255
    )

    description = models.TextField(
        blank=True
    )

    class Meta:
        ordering = ["name"]

        constraints = [
            models.UniqueConstraint(
                fields=["event", "name"],
                name="unique_event_theme"
            ),
        ]

    def __str__(self):
        return self.name


# ==========================================
# MODEL 7 : EXTERNAL INVITATION
# ==========================================

def invitation_expiration():
    return timezone.now() + timedelta(days=7)


class ExternalInvitation(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        ACCEPTED = "ACCEPTED", "Acceptée"
        DECLINED = "DECLINED", "Refusée"
        EXPIRED = "EXPIRED", "Expirée"
        CANCELLED = "CANCELLED", "Annulée"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="external_invitations"
    )

    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_external_invitations"
    )

    first_name = models.CharField(max_length=150)

    last_name = models.CharField(max_length=150)

    email = models.EmailField()

    institution_name = models.CharField(max_length=255)

    country = models.CharField(max_length=100)

    expertise = models.TextField(blank=True)

    role = models.CharField(
        max_length=20,
        choices=CommitteeMember.Role.choices,
        default=CommitteeMember.Role.REVIEWER
    )

    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    expires_at = models.DateTimeField(
        default=invitation_expiration
    )

    responded_at = models.DateTimeField(
        null=True,
        blank=True
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="external_invitations"
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("email"),
                "event",
                condition=models.Q(status="PENDING"),
                name="unique_pending_external_invitation"
            )
        ]

    @property
    def is_valid(self):
        return (
            self.status == self.Status.PENDING
            and self.expires_at > timezone.now()
        )

    def __str__(self):
        return f"{self.email} - {self.event.title}"


# ==========================================
# MODEL 8 : EVENT TYPE POLICY
# CDC V2 - EV-01 / RG-02
# Référentiel configurable des manifestations
# ==========================================

class EventTypePolicy(models.Model):

    event_type = models.CharField(
        max_length=20,
        choices=Event.EventType.choices,
        unique=True
    )

    allowed_scopes = models.JSONField(
        default=list
    )

    is_active = models.BooleanField(
        default=True
    )

    def __str__(self):
        return self.get_event_type_display()


# ==========================================
# MODEL 9 : SUBMISSION DELAY POLICY
# CDC V2 - EV-02 / RG-14
# Délais minimaux configurables
# ==========================================

class SubmissionDelayPolicy(models.Model):

    scope = models.CharField(
        max_length=20,
        choices=Event.Scope.choices,
        unique=True
    )

    minimum_days = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(minimum_days__gte=1),
                name="submission_delay_minimum_one_day"
            )
        ]

    def __str__(self):
        return (
            f"{self.get_scope_display()} "
            f"- {self.minimum_days} jours"
        )


# ==========================================
# MODEL 10 : EVENT BUDGET ITEM
# CDC V2 - EV-01
# Budget prévisionnel par poste
# ==========================================

class EventBudgetItem(models.Model):

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="budget_items"
    )

    label = models.CharField(
        max_length=150
    )

    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )

    class Meta:
        ordering = ["id"]

        constraints = [
            models.UniqueConstraint(
                fields=["event", "label"],
                name="unique_event_budget_item"
            ),

            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="event_budget_item_positive"
            ),
        ]

    def __str__(self):
        return f"{self.label} - {self.amount} DA"



class UniversityCalendarPeriod(models.Model):
    class Kind(models.TextChoices):
        HOLIDAY = 'HOLIDAY', 'Jour férié'
        VACATION = 'VACATION', 'Vacances'
        EXAM = 'EXAM', 'Examens'

    label = models.CharField(max_length=255)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ['start_date', 'id']
        constraints = [models.CheckConstraint(condition=Q(end_date__gte=F('start_date')), name='university_calendar_valid_dates')]

    def __str__(self):
        return self.label

# ==========================================
# MODEL 12 : EVENT DOCUMENT
# Dossier documentaire de la manifestation
# ==========================================

class EventDocument(models.Model):
    MAX_FILE_SIZE = 10 * 1024 * 1024
    MAX_DOCUMENTS = 5

    class Category(models.TextChoices):
        DOSSIER = "DOSSIER", "Dossier scientifique"
        ANNOUNCEMENT = "ANNOUNCEMENT", "Annonce officielle"
        PROGRAMME = "PROGRAMME", "Programme prévisionnel"
        BUDGET = "BUDGET", "Justificatif budgétaire"
        CALL = "CALL", "Appel à communications"
        OTHER = "OTHER", "Autre document"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="event_documents"
    )
    original_name = models.CharField(max_length=255)
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.DOSSIER
    )
    content = models.BinaryField(editable=False)
    mime_type = models.CharField(max_length=150)
    file_size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_event_documents",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(file_size__gte=1, file_size__lte=10485760),
                name="event_document_valid_size",
            ),
        ]

    def __str__(self):
        return self.original_name
