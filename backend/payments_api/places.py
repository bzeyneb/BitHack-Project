"""Capacite en presentiel, annulations et liste d'attente (RG-10, IN-05)."""

from datetime import timedelta

from django.utils import timezone

from registrations.models import Registration

from . import mailing
from .models import EventConfig, RegistrationInfo, WaitingEntry

DELAI_HEURES = 48


def inscriptions_actives(event_id):
    """Inscriptions de l'evenement, annulations exclues."""
    return Registration.objects.filter(event_id=event_id).exclude(
        cancellation__isnull=False
    )


def occupees(event_id):
    return (
        inscriptions_actives(event_id)
        .exclude(info__mode=RegistrationInfo.Mode.ONLINE)
        .count()
    )


def reservees(event_id):
    """Places proposees a une personne de la liste d'attente (delai non expire)."""
    return WaitingEntry.objects.filter(
        event_id=event_id,
        notified_at__isnull=False,
        converted_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).count()


def capacite(event_id):
    config = EventConfig.objects.filter(event_id=event_id).first()
    return config.capacity_onsite if config else None


def places_libres(event_id):
    """None si la capacite n'est pas limitee."""
    cap = capacite(event_id)
    if cap is None:
        return None
    return max(0, cap - occupees(event_id) - reservees(event_id))


def promouvoir(event_id):
    """Propose les places libres aux premiers de la liste d'attente (e-mail envoye)."""
    notifiees = []
    while True:
        libres = places_libres(event_id)
        if libres is None or libres <= 0:
            break
        entree = (
            WaitingEntry.objects.select_related("event")
            .filter(event_id=event_id, notified_at__isnull=True)
            .order_by("created_at", "id")
            .first()
        )
        if entree is None:
            break
        maintenant = timezone.now()
        entree.notified_at = maintenant
        entree.expires_at = maintenant + timedelta(hours=DELAI_HEURES)
        entree.save(update_fields=["notified_at", "expires_at"])
        mailing.place_liberee(entree, DELAI_HEURES)
        notifiees.append(entree)
    return notifiees
