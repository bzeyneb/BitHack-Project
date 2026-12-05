
from django.db import models
from django.conf import settings

from events.models import Event


class NotificationQuerySet(models.QuerySet):

    def bulk_create(self, objs, *args, **kwargs):
        """bulk_create n'emet pas post_save : envoyer aussi les e-mails."""
        from .notifications import email_if_external

        created = super().bulk_create(objs, *args, **kwargs)
        for notification in created:
            email_if_external(notification)
        return created


# ==========================================
# MODEL 16 : NOTIFICATION
# ==========================================

class Notification(models.Model):

    class NotificationType(models.TextChoices):
        EVENT = "EVENT", "Manifestation"
        VALIDATION = "VALIDATION", "Validation"
        INVITATION = "INVITATION", "Invitation"
        SUBMISSION = "SUBMISSION", "Communication"
        REVIEW = "REVIEW", "Évaluation"
        DECISION = "DECISION", "Décision scientifique"
        REGISTRATION = "REGISTRATION", "Inscription"
        PAYMENT = "PAYMENT", "Paiement"
        DOCUMENT = "DOCUMENT", "Document"
        REMINDER = "REMINDER", "Rappel"
        SYSTEM = "SYSTEM", "Système"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications"
    )

    type = models.CharField(
        max_length=20,
        choices=NotificationType.choices
    )

    title = models.CharField(
        max_length=255
    )

    message = models.TextField()

    is_read = models.BooleanField(
        default=False
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    objects = NotificationQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["user", "is_read", "created_at"]
            ),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.title}"


# ==========================================
# MODEL 17 : AUDIT LOG
# ==========================================

class AuditLog(models.Model):

    class Action(models.TextChoices):
        CREATE = "CREATE", "Création"
        UPDATE = "UPDATE", "Modification"
        DELETE = "DELETE", "Suppression"
        SUBMIT = "SUBMIT", "Soumission"
        APPROVE = "APPROVE", "Approbation"
        REJECT = "REJECT", "Refus"
        PUBLISH = "PUBLISH", "Publication"
        INVITE = "INVITE", "Invitation"
        ASSIGN = "ASSIGN", "Affectation"
        REVIEW = "REVIEW", "Évaluation"
        DECIDE = "DECIDE", "Décision"
        PAYMENT = "PAYMENT", "Paiement"
        CHECK_IN = "CHECK_IN", "Contrôle de présence"
        GENERATE = "GENERATE", "Génération document"
        REVOKE = "REVOKE", "Révocation"
        LOGIN = "LOGIN", "Connexion"
        ACCESS_DENIED = "ACCESS_DENIED", "Accès refusé"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="audit_logs"
    )

    event = models.ForeignKey(
        Event,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs"
    )

    action = models.CharField(
        max_length=30,
        choices=Action.choices,
        db_index=True
    )

    target_type = models.CharField(
        max_length=100
    )

    target_id = models.CharField(
        max_length=100,
        blank=True
    )

    details = models.JSONField(
        default=dict,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["event", "created_at"]
            ),
            models.Index(
                fields=["actor", "created_at"]
            ),
        ]

    def __str__(self):
        return (
            f"{self.action} - "
            f"{self.target_type} - "
            f"{self.created_at}"
        )
