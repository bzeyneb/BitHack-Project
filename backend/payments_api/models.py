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


class OrganizationMember(models.Model):
    """Membre du comite d'organisation ou benevole, declare par l'organisateur (RG-11, RG-17)."""

    class Role(models.TextChoices):
        PRESIDENT = "PRESIDENT", "Président"
        TREASURER = "TREASURER", "Trésorier"
        LOGISTICS = "LOGISTICS", "Logistique"
        COMMUNICATION = "COMMUNICATION", "Communication"
        VOLUNTEER = "VOLUNTEER", "Bénévole"

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="organization_members"
    )
    full_name = models.CharField(max_length=255)
    role = models.CharField(max_length=20, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["role", "full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.get_role_display()})"


class Attestation(models.Model):
    """Attestation delivree (evaluateur, comite d'organisation, benevolat), verifiable par QR code."""

    class Kind(models.TextChoices):
        EVALUATOR = "EVALUATOR", "Évaluateur"
        ORGANIZER = "ORGANIZER", "Comité d'organisation"
        VOLUNTEER = "VOLUNTEER", "Bénévolat"
        PRESENTER = "PRESENTER", "Communication"

    code = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="attestations"
    )
    kind = models.CharField(max_length=12, choices=Kind.choices)
    ref_id = models.PositiveIntegerField()
    holder_name = models.CharField(max_length=255)
    role_label = models.CharField(max_length=120, blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    is_revoked = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "kind", "ref_id"], name="unique_attestation_par_cible"
            )
        ]

    def __str__(self):
        return f"{self.get_kind_display()} - {self.holder_name}"


class CategoryOnlinePrice(models.Model):
    """Tarif en ligne d'une categorie, s'il differe du tarif en presentiel (RG-09)."""

    category = models.OneToOneField(
        "registrations.RegistrationCategory",
        on_delete=models.CASCADE,
        related_name="online_price_info",
    )
    price = models.DecimalField(max_digits=12, decimal_places=2)

    def __str__(self):
        return f"{self.category} - en ligne : {self.price} DA"


class Cancellation(models.Model):
    """Annulation d'une inscription (IN-05) : la place est liberee, l'historique est conserve."""

    registration = models.OneToOneField(
        "registrations.Registration",
        on_delete=models.CASCADE,
        related_name="cancellation",
    )
    cancelled_at = models.DateTimeField(auto_now_add=True)
    was_paid = models.BooleanField(default=False)
    refund_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return f"Annulation - {self.registration}"


class WaitingEntry(models.Model):
    """Liste d'attente quand la capacite en presentiel est atteinte (IN-05)."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="waiting_list"
    )
    category = models.ForeignKey(
        "registrations.RegistrationCategory", on_delete=models.CASCADE, related_name="+"
    )
    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    consent_at = models.DateTimeField()
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    notified_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    converted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "email"], name="unique_attente_par_email"
            )
        ]

    def __str__(self):
        return f"{self.full_name} (attente)"


class Lodging(models.Model):
    """Hebergement en residence universitaire, places limitees (IN-06)."""

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="lodgings"
    )
    name = models.CharField(max_length=150)
    description = models.CharField(max_length=255, blank=True)
    places = models.PositiveIntegerField()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.places} places)"


class LodgingBooking(models.Model):
    registration = models.OneToOneField(
        "registrations.Registration",
        on_delete=models.CASCADE,
        related_name="lodging_booking",
    )
    lodging = models.ForeignKey(
        Lodging, on_delete=models.CASCADE, related_name="bookings")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.registration} - {self.lodging}"


class ArchiveDeposit(models.Model):
    """Depot simule des actes : archivage BIB puis indexation ASJP (D-05, API simulees)."""

    class Target(models.TextChoices):
        BIB = "BIB", "Archivage BIB"
        ASJP = "ASJP", "Indexation ASJP"

    event = models.ForeignKey(
        "events.Event", on_delete=models.CASCADE, related_name="archive_deposits"
    )
    target = models.CharField(max_length=4, choices=Target.choices)
    reference = models.CharField(max_length=60)
    doi = models.CharField(max_length=120, blank=True)
    checksum = models.CharField(max_length=64)
    items = models.PositiveIntegerField(default=0)
    deposited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    deposited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "target"], name="unique_depot_par_cible"
            )
        ]

    def __str__(self):
        return f"{self.get_target_display()} - {self.reference}"
