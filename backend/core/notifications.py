"""Service de notification : in-app pour tous, e-mail pour les externes."""
from contextlib import contextmanager
from contextvars import ContextVar

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction

from . import emails

_muted = ContextVar("notifications_muted", default=False)


@contextmanager
def muted():
    """Neutralise les envois automatiques (chargement des donnees de demo)."""
    token = _muted.set(True)
    try:
        yield
    finally:
        _muted.reset(token)


def is_muted():
    return _muted.get()


def send_email_later(address, title, message, **options):
    """Envoi apres validation de la transaction ; un SMTP absent ne bloque rien."""
    if is_muted() or not address:
        return
    # Avec un serveur reel, ne pas ecrire aux adresses fictives de la demo.
    if settings.EMAIL_HOST_USER and address.lower().endswith("@example.com"):
        return
    mail = emails.build(address, title, message, **options)
    transaction.on_commit(lambda: mail.send(fail_silently=True))


def email_if_external(notification):
    user = notification.user
    profile = getattr(user, "profile", None)
    if profile and profile.is_external:
        send_email_later(
            user.email, notification.title, notification.message,
            kind=notification.type, event=notification.event,
            name=user.get_full_name(),
        )


def notify_users(users, *, event, kind, title, message):
    from .models import Notification

    if is_muted():
        return
    for user in users:
        Notification.objects.create(
            user=user, event=event, type=kind, title=title, message=message
        )


def notify_person(email, *, event, kind, title, message, user=None, **options):
    """Participant avec compte : notification. Sans compte : e-mail seul.

    Les options (nom, details, bouton) habillent l'e-mail.
    """
    if is_muted():
        return
    if user is None:
        user = get_user_model().objects.filter(
            email__iexact=email, is_active=True
        ).first()
    if user is None:
        send_email_later(email, title, message, kind=kind, event=event, **options)
        return
    notify_users([user], event=event, kind=kind, title=title, message=message)


def validators_for(event, group):
    """Responsables d'un niveau rattaches a l'entite de l'evenement ou au-dessus."""
    ids = []
    institution = event.institution
    while institution and institution.id not in ids:
        ids.append(institution.id)
        institution = institution.parent
    return get_user_model().objects.filter(
        is_active=True,
        groups__name=group,
        profile__institution_id__in=ids,
    ).exclude(pk=event.organizer_id)
