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


class EventCapacity(models.Model):
    """RG-10 : nombre maximal d'inscrits en presentiel."""

    event = models.OneToOneField(
        "events.Event", on_delete=models.CASCADE, related_name="capacity"
    )
    onsite_capacity = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.event} : {self.onsite_capacity} places"


class Cancellation(models.Model):
    """Bonus : annulation d'une inscription par le participant.

    Le remboursement est simule : on enregistre le montant du, l'organisation
    le verse hors de la plateforme.
    """

    registration = models.OneToOneField(
        "registrations.Registration",
        on_delete=models.CASCADE,
        related_name="cancellation",
    )
    cancelled_at = models.DateTimeField(auto_now_add=True)
    was_paid = models.BooleanField(default=False)
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return f"Annulation de {self.registration}"


class ArchiveDeposit(models.Model):
    """Depot simule des actes : archivage BIB puis indexation ASJP."""

    class Target(models.TextChoices):
        BIB = "BIB", "Archivage BIB"
        ASJP = "ASJP", "Indexation ASJP"

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="archive_deposits")
    target = models.CharField(max_length=4, choices=Target.choices)
    reference = models.CharField(max_length=60)
    doi = models.CharField(max_length=120, blank=True)
    checksum = models.CharField(max_length=64)
    items = models.PositiveIntegerField(default=0)
    deposited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+")
    deposited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["event", "target"], name="unique_depot_par_cible")]

    def __str__(self):
        return f"{self.get_target_display()} - {self.reference}"


class Lodging(models.Model):
    """Bonus IN-06 : hebergement en residence universitaire, places limitees."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="lodgings")
    name = models.CharField(max_length=150)
    description = models.CharField(max_length=255, blank=True)
    places = models.PositiveIntegerField()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.places} places)"


class LodgingBooking(models.Model):
    registration = models.OneToOneField(
        "registrations.Registration", on_delete=models.CASCADE,
        related_name="lodging_booking")
    lodging = models.ForeignKey(
        Lodging, on_delete=models.CASCADE, related_name="bookings")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.registration} - {self.lodging}"
