"""Evenements metier qui declenchent une notification."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from django.contrib.auth import get_user_model
from events import workflow
from payments_api.online import join_url
from programs.models import ScientificGuest
from documents.models import Attestation, Document
from events.models import CommitteeMember, Event, Validation
from registrations.models import Payment
from submissions.models import Submission

from .models import Notification
from .notifications import (
    email_if_external,
    notify_person,
    notify_users,
    validators_for,
)

Kind = Notification.NotificationType


User = get_user_model()


def certificate_options(name, code):
    return {
        "name": name,
        "details": [("Code de vérification", str(code))],
        "action_url": f"{settings.FRONTEND_URL.rstrip('/')}/verification/{code}",
        "action_label": "Vérifier mon attestation",
    }


@receiver(post_save, sender=Notification)
def mail_external_recipient(sender, instance, created, **kwargs):
    if created:
        email_if_external(instance)


@receiver(post_save, sender=Event)
def event_waiting_for_validation(sender, instance, update_fields, **kwargs):
    if "status" not in (update_fields or ()):
        return
    levels = {value: level for level, value in workflow.PENDING.items()}
    level = levels.get(instance.status)
    if level is None:
        return
    if level == "N1":
        validators = User.objects.filter(
            groups__name__in=["N1", "N4"],
            profile__institution=instance.institution,
        ).exclude(pk=instance.organizer_id).distinct()
    else:
        validators = validators_for(instance, level)
    warnings = " ".join(workflow.warnings_for(instance))
    notify_users(
        validators,
        event=instance,
        kind=Kind.VALIDATION,
        title="Manifestation à valider",
        message=f"« {instance.title} » attend votre décision ({level}). {warnings}".strip(),
    )
    if warnings and "submitted_at" in update_fields:
        notify_users(
            [instance.organizer],
            event=instance,
            kind=Kind.VALIDATION,
            title="Chevauchement de dates",
            message=warnings,
        )


@receiver(post_save, sender=Validation)
def organizer_learns_decision(sender, instance, created, **kwargs):
    if not created:
        return
    approved = instance.decision == Validation.Decision.APPROVED
    verdict = "validée" if approved else "refusée"
    message = (
        f"« {instance.event.title} » a été {verdict} au niveau "
        f"{instance.level}."
    )
    if instance.comment:
        label = "Avis" if approved else "Motif"
        message += f" {label} : {instance.comment}"
    notify_users(
        [instance.event.organizer],
        event=instance.event,
        kind=Kind.VALIDATION,
        title=f"Manifestation {verdict}",
        message=message,
    )


@receiver(post_save, sender=CommitteeMember)
def committee_invitation(sender, instance, created, **kwargs):
    if not created or instance.invitation_status != (
        CommitteeMember.InvitationStatus.PENDING
    ):
        return
    notify_users(
        [instance.user],
        event=instance.event,
        kind=Kind.INVITATION,
        title="Invitation au comité scientifique",
        message=(
            f"Vous êtes invité au comité de « {instance.event.title} » "
            f"({instance.get_role_display()})."
        ),
    )


@receiver(post_save, sender=Payment)
def payment_result(sender, instance, created, **kwargs):
    if not created or instance.status == Payment.Status.PENDING:
        return
    registration = instance.registration
    if instance.status == Payment.Status.SUCCESS:
        title = "Inscription et paiement confirmés"
        detail = f"Paiement de {instance.amount} DA confirmé."
        if registration.attendance_mode == "ONLINE":
            detail += f" Votre lien personnel de connexion : {join_url(registration)}"
    else:
        title = "Paiement échoué"
        detail = "Votre inscription reste en attente de paiement."
    notify_person(
        registration.email,
        user=registration.user,
        event=registration.event,
        kind=Kind.PAYMENT,
        title=title,
        message=f"{registration.event.title} : {detail}",
        name=registration.full_name,
        details=[
            ("Montant", f"{instance.amount} DA"),
            ("Référence d'inscription", str(registration.reference)),
        ],
        action_url=(
            f"{settings.FRONTEND_URL.rstrip('/')}"
            f"/verifier-inscription/{registration.reference}"
        ),
        action_label=(
            "Voir mon inscription"
            if instance.status == Payment.Status.SUCCESS
            else "Voir mon inscription en attente"
        ),
    )


@receiver(post_save, sender=Document)
def certificate_available(sender, instance, created, **kwargs):
    if not created or instance.document_type != (
        Document.DocumentType.CERTIFICATE
    ):
        return
    registration = instance.registration
    notify_person(
        registration.email,
        user=registration.user,
        event=registration.event,
        kind=Kind.DOCUMENT,
        title="Attestation disponible",
        message=(
            f"Votre attestation pour « {registration.event.title} » "
            f"est disponible. Code de vérification : "
            f"{instance.verification_code}"
        ),
        **certificate_options(registration.full_name, instance.verification_code),
    )


@receiver(post_save, sender=Attestation)
def attestation_available(sender, instance, created, **kwargs):
    if not created:
        return
    notify_person(
        instance.email,
        event=instance.event,
        kind=Kind.DOCUMENT,
        title="Attestation disponible",
        message=(
            f"Attestation ({instance.get_kind_display()}) pour "
            f"« {instance.event.title} ». Code de vérification : "
            f"{instance.verification_code}"
        ),
        **certificate_options(instance.full_name, instance.verification_code),
    )


@receiver(post_save, sender=Submission)
def co_authors_informed(sender, instance, update_fields, **kwargs):
    """Le deposant est deja notifie par les services ; ici les co-auteurs."""
    fields = update_fields or ()
    if "is_withdrawn" in fields and instance.is_withdrawn:
        title = "Communication retirée du programme"
    elif "decision" in fields and instance.decision != "PENDING":
        title = f"Décision : {instance.get_decision_display()}"
    else:
        return
    submitter = instance.submitted_by.email.lower()
    for author in instance.authors.all():
        if author.email.lower() == submitter:
            continue
        notify_person(
            author.email,
            event=instance.event,
            kind=Kind.DECISION,
            title=title,
            message=f"Communication « {instance.title} ».",
            name=author.full_name,
        )


@receiver(post_save, sender=ScientificGuest)
def remote_guest_receives_link(sender, instance, created, **kwargs):
    """Etape 5 : l'invite a distance recoit le lien visio de sa session."""
    session = instance.session
    if not (created and instance.is_remote and session and session.meeting_url):
        return
    notify_person(
        instance.email,
        event=instance.event,
        kind=Kind.INVITATION,
        title="Votre intervention à distance",
        message=(
            f"Session « {session.title} » de « {instance.event.title} ». "
            f"Lien visio : {session.meeting_url}"
        ),
        name=instance.full_name,
        action_url=session.meeting_url,
        action_label="Rejoindre la visioconférence",
    )
