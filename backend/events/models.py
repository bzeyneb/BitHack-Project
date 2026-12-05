
from django.db import models
from django.conf import settings
from django.db.models import Q, F
from django.core.validators import MinValueValidator
from accounts.models import Institution
import uuid

from datetime import timedelta
from django.conf import settings
from django.utils import timezone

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
        INTL_COLLOQUIUM = "INTL_COLLOQUIUM", "Colloque international"
        NAT_COLLOQUIUM = "NAT_COLLOQUIUM", "Colloque national"
        INTL_SCHOOL = "INTL_SCHOOL", "École thématique internationale"
        NATIONAL_SCHOOL = "NATIONAL_SCHOOL", "École thématique nationale"
        DOCTORAL_DAY = "DOCTORAL_DAY", "Journée doctorale"
        ROUND_TABLE = "ROUND_TABLE", "Table ronde / conférence-débat"
        OTHER = "OTHER", "Autre"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        PENDING_N1 = "PENDING_N1", "En attente N1"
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

    class Format(models.TextChoices):
        ONSITE = "ONSITE", "Présentiel"
        HYBRID = "HYBRID", "Hybride"
        ONLINE = "ONLINE", "En ligne"

    format = models.CharField(
        max_length=10, choices=Format.choices, default=Format.ONSITE
    )

    room = models.ForeignKey(
        "events.Room", on_delete=models.PROTECT, null=True, blank=True,
        related_name="events"
    )

    # [{"label": "RESTAURATION", "amount": "1000.00"}]
    budget_lines = models.JSONField(default=list, blank=True)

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

    submitted_at = models.DateTimeField(null=True, blank=True)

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
        N1 = "N1", "Département / laboratoire"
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


class EventTypeRule(models.Model):
    """RG-02 / RG-14 : liste fixe des types, geree par le rectorat."""

    class Scope(models.TextChoices):
        INTERNATIONAL = "INTERNATIONAL", "Internationale"
        NATIONAL = "NATIONAL", "Nationale"
        LOCAL = "LOCAL", "Locale"

    code = models.CharField(
        max_length=20, unique=True, choices=Event.EventType.choices
    )
    scope = models.CharField(max_length=15, choices=Scope.choices)
    min_days = models.PositiveIntegerField()
    reaches_rectorate = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.get_code_display()


class OrganisationMember(models.Model):
    """RG-17 : comite d'organisation, distinct du comite scientifique."""

    class Role(models.TextChoices):
        PRESIDENT = "PRESIDENT", "Président"
        TREASURER = "TREASURER", "Trésorier"
        LOGISTICS = "LOGISTICS", "Logistique"
        COMMUNICATION = "COMMUNICATION", "Communication"
        VOLUNTEER = "VOLUNTEER", "Bénévole"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="organisation_members"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organisation_memberships"
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"],
                name="unique_event_organisation_member"
            ),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()}"


class CalendarPeriod(models.Model):
    """RG-03 : calendrier universitaire tenu par le rectorat."""

    class Kind(models.TextChoices):
        HOLIDAY = "HOLIDAY", "Jour férié"
        VACATION = "VACATION", "Vacances"
        EXAMS = "EXAMS", "Période d'examens"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    label = models.CharField(max_length=150)
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["label", "start_date"], name="unique_calendar_period"
            ),
        ]

    def __str__(self):
        return f"{self.label} ({self.start_date})"


class Room(models.Model):
    """Salle d'une entite, ou salle proposee par le service R13 (mock)."""

    class Source(models.TextChoices):
        ENTITY = "ENTITY", "Salle de l'entité"
        R13 = "R13", "Réservation R13"

    name = models.CharField(max_length=150, unique=True)
    source = models.CharField(
        max_length=10, choices=Source.choices, default=Source.ENTITY
    )
    institution = models.ForeignKey(
        Institution, on_delete=models.PROTECT, null=True, blank=True,
        related_name="rooms"
    )
    capacity = models.PositiveIntegerField(default=0)
    # Reservations deja connues du mock R13 : [["debut ISO", "fin ISO"]]
    external_bookings = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class EventDocument(models.Model):
    """Document scientifique joint a la proposition (stockage prive)."""

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="documents"
    )
    file = models.FileField(upload_to="events/documents/")
    original_name = models.CharField(max_length=200)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="event_documents",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at", "id"]

    def __str__(self):
        return self.original_name
