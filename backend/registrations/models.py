
import uuid

from django.db import models
from django.conf import settings
from django.db.models import Q
from django.db.models.functions import Lower
from django.core.validators import MinValueValidator

from accounts.models import Institution
from events.models import Event


# ==========================================
# MODEL 11 : REGISTRATION CATEGORY
# ==========================================

class RegistrationCategory(models.Model):

    class CategoryType(models.TextChoices):
        PRESENTER = "PRESENTER", "Communicant"
        AUDITOR = "AUDITOR", "Auditeur"
        STUDENT = "STUDENT", "Étudiant"
        GUEST = "GUEST", "Invité"
        VOLUNTEER = "VOLUNTEER", "Bénévole"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="registration_categories"
    )

    name = models.CharField(
        max_length=20,
        choices=CategoryType.choices
    )

    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )

    # Tarif en ligne ; vide : meme tarif qu'en presentiel.
    online_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )

    description = models.TextField(
        blank=True
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:
        verbose_name_plural = "Registration categories"

        constraints = [
            models.UniqueConstraint(
                fields=["event", "name"],
                name="unique_event_registration_category"
            ),
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="registration_category_positive_price"
            ),
        ]

    def __str__(self):
        return f"{self.event.title} - {self.get_name_display()}"


# ==========================================
# MODEL 12 : REGISTRATION
# ==========================================

class Registration(models.Model):

    class AttendanceMode(models.TextChoices):
        ONSITE = "ONSITE", "Présentiel"
        ONLINE = "ONLINE", "En ligne"

    attendance_mode = models.CharField(
        max_length=10,
        choices=AttendanceMode.choices,
        default=AttendanceMode.ONSITE
    )

    consent_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Diet(models.TextChoices):
        STANDARD = "STANDARD", "Standard"
        VEGETARIAN = "VEGETARIAN", "Végétarien"
        GLUTEN_FREE = "GLUTEN_FREE", "Sans gluten"
        DIABETIC = "DIABETIC", "Diabétique"

    # Bonus : repas et besoins particuliers (facultatifs).
    diet = models.CharField(max_length=12, choices=Diet.choices, blank=True)
    special_needs = models.CharField(max_length=300, blank=True)

    class PaymentStatus(models.TextChoices):
        PENDING = "PENDING", "En attente"
        PAID = "PAID", "Payé"
        FAILED = "FAILED", "Échoué"

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    event = models.ForeignKey(
        Event,
        on_delete=models.PROTECT,
        related_name="registrations"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="registrations"
    )

    full_name = models.CharField(
        max_length=255
    )

    email = models.EmailField()

    institution = models.ForeignKey(
        Institution,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="registrations"
    )

    category = models.ForeignKey(
        RegistrationCategory,
        on_delete=models.PROTECT,
        related_name="registrations"
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )

    payment_status = models.CharField(
        max_length=10,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True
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
            models.UniqueConstraint(
                Lower("email"),
                "event",
                name="unique_event_registration_email"
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="registration_positive_amount"
            ),
        ]

        indexes = [
            models.Index(
                fields=["event", "payment_status"]
            ),
        ]

    def __str__(self):
        return f"{self.full_name} - {self.event.title}"


# ==========================================
# MODEL 13 : PAYMENT
# ==========================================

class Payment(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "En attente"
        SUCCESS = "SUCCESS", "Réussi"
        FAILED = "FAILED", "Échoué"

    registration = models.ForeignKey(
        Registration,
        on_delete=models.PROTECT,
        related_name="payments"
    )

    transaction_ref = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    idempotency_key = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True
    )

    failure_reason = models.TextField(
        blank=True,
        default=""
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    confirmed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["registration"],
                condition=Q(status="SUCCESS"),
                name="unique_successful_registration_payment"
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="payment_positive_amount"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="SUCCESS",
                        confirmed_at__isnull=False
                    )
                    |
                    Q(
                        status__in=["PENDING", "FAILED"],
                        confirmed_at__isnull=True
                    )
                ),
                name="payment_valid_confirmation"
            ),
        ]

    def __str__(self):
        return f"{self.transaction_ref} - {self.status}"


class WaitingEntry(models.Model):
    """Bonus : liste d'attente quand le presentiel est complet."""

    class Status(models.TextChoices):
        WAITING = "WAITING", "En attente"
        PROMOTED = "PROMOTED", "Place attribuée"
        CLOSED = "CLOSED", "Close"

    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="waiting_list"
    )
    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    category = models.ForeignKey(
        RegistrationCategory, on_delete=models.PROTECT, related_name="waiting"
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.WAITING
    )
    registration = models.ForeignKey(
        Registration, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="waiting_entries",
    )
    consent_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"), "event",
                condition=Q(status="WAITING"),
                name="unique_waiting_email",
            ),
        ]

    def __str__(self):
        return f"{self.full_name} - {self.event.title}"
