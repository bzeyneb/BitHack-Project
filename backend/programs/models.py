from django.conf import settings
from django.db import models
from django.db.models import Q, F


class ProgramSettings(models.Model):

    event = models.OneToOneField(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="program_settings",
    )

    author_registration_deadline = models.DateTimeField(
        null=True,
        blank=True,
    )

    is_published = models.BooleanField(default=False)

    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.event.title


class ScientificSession(models.Model):

    class SessionType(models.TextChoices):
        ORAL = "ORAL", "Presentation orale"
        POSTER = "POSTER", "Session poster"
        KEYNOTE = "KEYNOTE", "Conference invitee"

    class Mode(models.TextChoices):
        ONSITE = "ONSITE", "Presentiel"
        ONLINE = "ONLINE", "En ligne"
        HYBRID = "HYBRID", "Hybride"

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="scientific_sessions",
    )

    theme = models.ForeignKey(
        "events.Theme",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="scientific_sessions",
    )

    title = models.CharField(max_length=255)

    session_type = models.CharField(
        max_length=20,
        choices=SessionType.choices,
        default=SessionType.ORAL,
    )

    mode = models.CharField(
        max_length=10,
        choices=Mode.choices,
        default=Mode.ONSITE,
    )

    start_at = models.DateTimeField()

    end_at = models.DateTimeField()

    room = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    meeting_url = models.URLField(
        max_length=1000,
        blank=True,
        default="",
    )

    chair_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    chair = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="chaired_scientific_sessions",
    )

    description = models.TextField(blank=True)

    is_completed = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at", "id"]

        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="program_session_valid_dates",
            ),
            models.CheckConstraint(
                condition=(
                    Q(mode="ONLINE") |
                    ~Q(room="")
                ),
                name="program_session_requires_room",
            ),
            models.CheckConstraint(
                condition=(
                    Q(mode="ONSITE") |
                    ~Q(meeting_url="")
                ),
                name="program_session_requires_meeting",
            ),
        ]

        indexes = [
            models.Index(fields=["event", "start_at"]),
            models.Index(fields=["room", "start_at"]),
        ]

    def __str__(self):
        return self.title


class SessionCommunication(models.Model):

    class PresentationMode(models.TextChoices):
        ONSITE = "ONSITE", "Presentiel"
        REMOTE = "REMOTE", "A distance"

    session = models.ForeignKey(
        ScientificSession,
        on_delete=models.CASCADE,
        related_name="communications",
    )

    submission = models.OneToOneField(
        "submissions.Submission",
        on_delete=models.PROTECT,
        related_name="program_placement",
    )

    presenter = models.ForeignKey(
        "submissions.SubmissionAuthor",
        on_delete=models.PROTECT,
        related_name="program_presentations",
    )

    presentation_mode = models.CharField(
        max_length=10,
        choices=PresentationMode.choices,
        default=PresentationMode.ONSITE,
    )

    position = models.PositiveIntegerField(default=1)

    duration_minutes = models.PositiveIntegerField(default=15)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["session", "position"],
                name="program_unique_communication_position",
            ),
            models.CheckConstraint(
                condition=Q(position__gte=1),
                name="program_positive_position",
            ),
            models.CheckConstraint(
                condition=Q(duration_minutes__gte=1),
                name="program_positive_duration",
            ),
        ]

    def __str__(self):
        return self.submission.title


class ScientificGuest(models.Model):

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="scientific_guests",
    )

    session = models.ForeignKey(
        ScientificSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="guests",
    )

    full_name = models.CharField(max_length=255)

    email = models.EmailField()

    affiliation = models.CharField(max_length=255)

    talk_title = models.CharField(max_length=500)

    biography = models.TextField(blank=True)

    is_remote = models.BooleanField(default=False)

    registration = models.OneToOneField(
        "registrations.Registration",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="scientific_guest",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("email"),
                "event",
                name="program_unique_event_guest",
            ),
        ]

    def __str__(self):
        return self.full_name
