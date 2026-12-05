"""E-mails de l'application (recu, annulation, place liberee).

Le backend d'envoi est celui de Django. En developpement (DEBUG) sans serveur SMTP
configure, les e-mails s'affichent dans la console du serveur. Un echec d'envoi ne
doit jamais bloquer une inscription ou un paiement.
"""

import os

from django.conf import settings
from django.core.mail import get_connection, send_mail


def _front():
    return os.environ.get("FRONTEND_URL", "http://localhost:5173").rstrip("/")


def _connexion():
    sans_serveur = getattr(settings, "EMAIL_HOST", "localhost") in (
        "", "localhost", "127.0.0.1")
    if settings.DEBUG and sans_serveur and "locmem" not in settings.EMAIL_BACKEND:
        return get_connection("django.core.mail.backends.console.EmailBackend")
    return get_connection(fail_silently=True, timeout=5)


def envoyer(sujet, corps, destinataire):
    try:
        send_mail(
            sujet,
            corps,
            settings.DEFAULT_FROM_EMAIL,
            [destinataire],
            fail_silently=True,
            connection=_connexion(),
        )
    except Exception:  # noqa: BLE001 - l'envoi ne doit jamais faire echouer la requete
        pass


def confirmation_paiement(reg):
    envoyer(
        f"Confirmation d'inscription - {reg.event.title}",
        (
            f"Bonjour {reg.full_name},\n\n"
            f"Votre inscription a « {reg.event.title} » est confirmée "
            f"(catégorie {reg.category.get_name_display()}, {reg.amount} DA).\n\n"
            "Retrouvez votre reçu et votre badge à tout moment :\n"
            f"{_front()}/mon-inscription/{reg.reference}\n\n"
            "Conservez ce message : il contient votre référence d'inscription."
        ),
        reg.email,
    )


def annulation(reg, rembourse):
    suite = (
        "Un remboursement vous sera effectué par l'organisation."
        if rembourse
        else "Aucun paiement n'avait été effectué."
    )
    envoyer(
        f"Annulation de votre inscription - {reg.event.title}",
        f"Bonjour {reg.full_name},\n\nVotre inscription a « {reg.event.title} » a été annulée. {suite}",
        reg.email,
    )


def place_liberee(entree, heures):
    envoyer(
        f"Une place s'est libérée - {entree.event.title}",
        (
            f"Bonjour {entree.full_name},\n\n"
            f"Une place en présentiel s'est libérée pour « {entree.event.title} ». "
            f"Elle vous est réservée pendant {heures} heures :\n"
            f"{_front()}/liste-attente?event={entree.event_id}&token={entree.token}\n\n"
            "Passé ce délai, la place sera proposée à la personne suivante."
        ),
        entree.email,
    )
