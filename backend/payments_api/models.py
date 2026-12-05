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
