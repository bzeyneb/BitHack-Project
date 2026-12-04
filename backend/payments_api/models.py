import uuid
from django.conf import settings
from django.db import models


class EventATS(models.Model):
    """Personnel ATS autorise a pointer les participants d'un evenement."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="ats_staff"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ats_events"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"], name="unique_ats_par_evenement"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.event}"


class EventConfig(models.Model):
    """Parametres d'inscription d'un evenement (RG-09, RG-10)."""

    event = models.OneToOneField(
        "events.Event", on_delete=models.CASCADE, related_name="registration_config"
    )
    capacity_onsite = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Nombre maximal d'inscrits en presentiel (vide = illimite)",
    )

    def __str__(self):
        return f"Configuration - {self.event}"


class RegistrationInfo(models.Model):
    """Informations propres a une inscription : consentement, mode, lien personnel."""

    class Mode(models.TextChoices):
        ONSITE = "ONSITE", "Presentiel"
        ONLINE = "ONLINE", "En ligne"

    registration = models.OneToOneField(
        "registrations.Registration", on_delete=models.CASCADE, related_name="info"
    )
    mode = models.CharField(
        max_length=10, choices=Mode.choices, default=Mode.ONSITE)
    consent_at = models.DateTimeField()
    personal_token = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False)

    def __str__(self):
        return f"{self.registration.full_name} - {self.get_mode_display()}"
