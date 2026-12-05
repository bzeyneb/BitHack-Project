from django.contrib.auth import get_user_model
from django.db import transaction, connection
from django.db.models import Q
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotFound,
)

from events.models import Event, Theme
from submissions.models import Submission, SubmissionAuthor
from core.models import AuditLog

from .models import (
    ScientificSession,
    SessionCommunication,
    ScientificGuest,
    ProgramSettings,
)
from events.models import Room
from events.rooms import externally_booked, rooms_for


def lock_program():
    # Serialize program writes across events in PostgreSQL.
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                [62831003],
            )


def get_event(event_id):
    try:
        return Event.objects.select_for_update().get(pk=event_id)
    except Event.DoesNotExist:
        raise NotFound("Manifestation introuvable.")


def check_program_permission(actor, event):
    if not actor or not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied("Authentification requise.")

    if (
        actor.pk == event.organizer_id
        and actor.groups.filter(name__in=["A2", "N1", "N4"]).exists()
    ):
        return

    if actor.is_superuser:
        return

    raise PermissionDenied(
        "Vous ne pouvez pas modifier ce programme."
    )


def check_event_status(event):
    if event.status != Event.Status.PUBLISHED:
        raise ValidationError(
            "La manifestation doit etre publiee."
        )


def overlapping_sessions(start_at, end_at):
    return ScientificSession.objects.filter(
        start_at__lt=end_at,
        end_at__gt=start_at,
    ).exclude(
        event__status=Event.Status.CANCELLED
    )


def validate_session(event, data, instance=None):
    start_at = data.get("start_at")
    end_at = data.get("end_at")
    title = str(data.get("title") or "").strip()
    room = " ".join(str(data.get("room") or "").split())
    meeting_url = str(data.get("meeting_url") or "").strip()

    mode = data.get("mode", "ONSITE")
    session_type = data.get("session_type", "ORAL")

    if not title:
        raise ValidationError({"title": "Titre obligatoire."})

    if mode not in ScientificSession.Mode.values:
        raise ValidationError({"mode": "Mode invalide."})

    if session_type not in ScientificSession.SessionType.values:
        raise ValidationError(
            {"session_type": "Type de session invalide."}
        )

    if not start_at or not end_at or end_at <= start_at:
        raise ValidationError(
            {"end_at": "La fin doit etre apres le debut."}
        )

    if not event.start_date or not event.end_date:
        raise ValidationError(
            "Les dates de la manifestation sont obligatoires."
        )

    if start_at < event.start_date or end_at > event.end_date:
        raise ValidationError(
            "La session doit respecter les dates de la manifestation."
        )

    theme = data.get("theme")

    if theme and theme.event_id != event.id:
        raise ValidationError(
            {"theme": "Ce theme appartient a une autre manifestation."}
        )

    if mode in ["ONSITE", "HYBRID"] and not room:
        raise ValidationError({"room": "Salle obligatoire."})

    if mode in ["ONLINE", "HYBRID"] and not meeting_url:
        raise ValidationError(
            {"meeting_url": "Lien de visioconference obligatoire."}
        )

    if mode == "ONLINE" and room:
        raise ValidationError(
            {"room": "Une session en ligne ne reserve pas de salle."}
        )

    if meeting_url:
        try:
            URLValidator(schemes=["http", "https"])(meeting_url)
        except DjangoValidationError:
            raise ValidationError(
                {"meeting_url": "Lien de visioconference invalide."}
            )

    # RG-16 : hybride ou en ligne, chaque session a un lien visio.
    if event.format != "ONSITE" and (mode == "ONSITE" or not meeting_url):
        raise ValidationError({
            "meeting_url":
            "Manifestation hybride ou en ligne : choisissez le mode hybride "
            "ou en ligne et indiquez le lien de visioconference."
        })

    # RG-04 : salle du referentiel de l'entite ou proposee par R13.
    if room and Room.objects.exists():
        allowed = rooms_for(event.institution)
        chosen = allowed.filter(name__iexact=room).first()
        if chosen is None:
            raise ValidationError({
                "room": "Salle inconnue. Salles proposees : "
                + ", ".join(allowed.values_list("name", flat=True)) + "."
            })
        if externally_booked(chosen, start_at, end_at) or Event.objects.filter(
            room=chosen, start_date__lt=end_at, end_date__gt=start_at
        ).exclude(pk=event.pk).exclude(
            status__in=[Event.Status.DRAFT, Event.Status.CANCELLED]
        ).exists():
            raise ValidationError({
                "room": "Cette salle est deja occupee pendant cet horaire."
            })

    overlaps = overlapping_sessions(start_at, end_at)

    if instance:
        overlaps = overlaps.exclude(pk=instance.pk)

    if room and overlaps.filter(room__iexact=room).exists():
        raise ValidationError({
            "room": "Cette salle est deja occupee pendant cet horaire."
        })

    chair = data.get("chair")

    if chair and overlaps.filter(chair=chair).exists():
        raise ValidationError({
            "chair": "Ce president de session est deja occupe."
        })

    data["title"] = title
    data["room"] = room
    data["meeting_url"] = meeting_url

    return data


@transaction.atomic
def create_session(*, event_id, actor, validated_data):
    lock_program()

    event = get_event(event_id)

    check_program_permission(actor, event)
    check_event_status(event)

    data = validate_session(event, dict(validated_data))

    session = ScientificSession.objects.create(
        event=event,
        **data,
    )

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.CREATE,
        target_type="ScientificSession",
        target_id=str(session.pk),
        details={
            "operation": "CREATE_SESSION",
            "title": session.title,
            "room": session.room,
            "start_at": session.start_at.isoformat(),
            "end_at": session.end_at.isoformat(),
        },
    )

    return session


@transaction.atomic
def add_communication(
    *,
    session_id,
    submission_id,
    presenter_id,
    actor,
    position=1,
    duration_minutes=15,
    presentation_mode="ONSITE",
):
    lock_program()

    try:
        event_id = ScientificSession.objects.values_list(
            "event_id", flat=True
        ).get(pk=session_id)
    except ScientificSession.DoesNotExist:
        raise NotFound("Session introuvable.")

    event = get_event(event_id)

    check_program_permission(actor, event)
    check_event_status(event)

    session = ScientificSession.objects.select_for_update().get(
        pk=session_id
    )

    try:
        submission = Submission.objects.select_for_update().get(
            pk=submission_id,
            event=event,
        )
    except Submission.DoesNotExist:
        raise NotFound("Communication introuvable.")

    if submission.decision != Submission.Decision.ACCEPTED:
        raise ValidationError(
            "Seules les communications acceptees sont autorisees."
        )

    if submission.is_withdrawn:
        raise ValidationError(
            "Cette communication a ete retiree du programme."
        )

    if submission.accepted_format != session.session_type:
        raise ValidationError(
            "Le format accepte ne correspond pas au type de session."
        )

    if session.theme_id and submission.theme_id != session.theme_id:
        raise ValidationError(
            "Le theme de la communication ne correspond pas a la session."
        )

    try:
        presenter = SubmissionAuthor.objects.get(
            pk=presenter_id,
            submission=submission,
        )
    except SubmissionAuthor.DoesNotExist:
        raise ValidationError(
            "Le presentateur doit etre un auteur de la communication."
        )

    if SessionCommunication.objects.filter(
        submission=submission
    ).exists():
        raise ValidationError(
            "Cette communication est deja programmee."
        )

    if presentation_mode not in ["ONSITE", "REMOTE"]:
        raise ValidationError("Mode de presentation invalide.")

    if session.mode == "ONLINE" and presentation_mode != "REMOTE":
        raise ValidationError(
            "Une session en ligne exige une presentation a distance."
        )

    if session.mode == "ONSITE" and presentation_mode == "REMOTE":
        raise ValidationError(
            "Une session presentielle ne permet pas de presentation distante."
        )

    if position < 1 or duration_minutes < 1:
        raise ValidationError(
            "La position et la duree doivent etre positives."
        )

    if session.communications.filter(position=position).exists():
        raise ValidationError(
            "Cette position est deja occupee."
        )

    overlaps = overlapping_sessions(
        session.start_at,
        session.end_at,
    ).exclude(pk=session.pk)

    if SessionCommunication.objects.filter(
        session__in=overlaps,
        presenter__email__iexact=presenter.email,
        submission__is_withdrawn=False,
    ).exists():
        raise ValidationError(
            "Ce presentateur participe deja a une session simultanee."
        )

    if ScientificGuest.objects.filter(
        session__in=overlaps,
        email__iexact=presenter.email,
    ).exists():
        raise ValidationError(
            "Ce presentateur intervient deja comme invite."
        )

    used_minutes = sum(
        session.communications.filter(
            submission__is_withdrawn=False,
        ).values_list(
            "duration_minutes",
            flat=True,
        )
    )

    available_minutes = (
        session.end_at - session.start_at
    ).total_seconds() / 60

    if used_minutes + duration_minutes > available_minutes:
        raise ValidationError(
            "La duree totale des presentations depasse celle de la session."
        )

    placement = SessionCommunication.objects.create(
        session=session,
        submission=submission,
        presenter=presenter,
        position=position,
        duration_minutes=duration_minutes,
        presentation_mode=presentation_mode,
    )

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.CREATE,
        target_type="SessionCommunication",
        target_id=str(placement.pk),
        details={
            "operation": "ADD_COMMUNICATION",
            "session_id": session.pk,
            "submission_id": submission.pk,
            "presenter_id": presenter.pk,
            "position": position,
            "duration_minutes": duration_minutes,
            "presentation_mode": presentation_mode,
        },
    )

    return placement

@transaction.atomic
def create_scientific_guest(*, event_id, actor, validated_data):
    from registrations.models import Registration, RegistrationCategory
    from core.models import Notification

    lock_program()

    event = get_event(event_id)

    check_program_permission(actor, event)
    check_event_status(event)

    data = dict(validated_data)

    email = data["email"].strip().lower()
    data["email"] = email

    session = data.get("session")

    if session:
        if session.event_id != event.id:
            raise ValidationError(
                "Cette session appartient a une autre manifestation."
            )

        session = ScientificSession.objects.select_for_update().get(
            pk=session.pk
        )

        data["session"] = session

        if session.mode == "ONLINE" and not data.get("is_remote", False):
            raise ValidationError(
                "Une session en ligne exige une intervention distante."
            )

        if session.mode == "ONSITE" and data.get("is_remote", False):
            raise ValidationError(
                "Cette session ne permet pas une intervention distante."
            )

        overlaps = overlapping_sessions(
            session.start_at,
            session.end_at,
        )

        if ScientificGuest.objects.filter(
            session__in=overlaps,
            email__iexact=email,
        ).exists():
            raise ValidationError(
                "Cet invite intervient deja pendant cet horaire."
            )

        if SessionCommunication.objects.filter(
            session__in=overlaps,
            presenter__email__iexact=email,
            submission__is_withdrawn=False,
        ).exists():
            raise ValidationError(
                "Cet invite presente deja une communication simultanee."
            )

    if ScientificGuest.objects.filter(
        event=event,
        email__iexact=email,
    ).exists():
        raise ValidationError(
            "Cet invite existe deja pour cette manifestation."
        )

    existing = Registration.objects.select_for_update().filter(
        event=event,
        email__iexact=email,
    ).first()

    if existing:
        if (
            existing.amount != 0
            or existing.payment_status != Registration.PaymentStatus.PAID
            or existing.category.name != "GUEST"
        ):
            raise ValidationError(
                "Une inscription existe deja. "
                "Veuillez verifier son statut avant de creer cet invite."
            )

        registration = existing

    else:
        category, _ = RegistrationCategory.objects.get_or_create(
            event=event,
            name="GUEST",
            defaults={
                "price": 0,
                "description": "Invite scientifique - inscription gratuite",
                "is_active": False,
            },
        )

        if category.price != 0:
            raise ValidationError(
                "La categorie des invites doit etre gratuite."
            )

        registration = Registration.objects.create(
            event=event,
            full_name=data["full_name"],
            email=email,
            category=category,
            amount=0,
            payment_status=Registration.PaymentStatus.PAID,
        )

    guest = ScientificGuest.objects.create(
        event=event,
        registration=registration,
        **data,
    )

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.CREATE,
        target_type="ScientificGuest",
        target_id=str(guest.pk),
        details={
            "operation": "CREATE_SCIENTIFIC_GUEST",
            "guest_id": guest.pk,
            "registration_id": registration.pk,
            "amount": "0.00",
            "session_id": session.pk if session else None,
        },
    )

    Notification.objects.create(
        user=actor,
        event=event,
        type="REGISTRATION",
        title="Invite scientifique inscrit",
        message=(
            f"{guest.full_name} a ete inscrit gratuitement "
            f"a {event.title}."
        ),
    )

    return guest

def session_snapshot(session):
    return {
        "title": session.title,
        "theme_id": session.theme_id,
        "session_type": session.session_type,
        "mode": session.mode,
        "room": session.room,
        "start_at": session.start_at.isoformat(),
        "end_at": session.end_at.isoformat(),
        "chair_id": session.chair_id,
        "chair_name": session.chair_name,
        "description": session.description,
    }


@transaction.atomic
def update_session(*, session_id, actor, validated_data, reason):
    from core.models import Notification

    lock_program()

    try:
        event_id = ScientificSession.objects.values_list(
            "event_id", flat=True
        ).get(pk=session_id)
    except ScientificSession.DoesNotExist:
        raise NotFound("Session introuvable.")

    event = get_event(event_id)

    check_program_permission(actor, event)
    check_event_status(event)

    session = ScientificSession.objects.select_for_update().get(
        pk=session_id
    )

    if session.is_completed:
        raise ValidationError(
            "Une session terminee ne peut pas etre modifiee."
        )

    reason = str(reason or "").strip()

    if not reason:
        raise ValidationError({
            "reason": "Le motif de modification est obligatoire."
        })

    before = session_snapshot(session)

    fields = [
        "theme",
        "title",
        "session_type",
        "mode",
        "start_at",
        "end_at",
        "room",
        "meeting_url",
        "chair",
        "chair_name",
        "description",
    ]

    data = {
        field: getattr(session, field)
        for field in fields
    }

    data.update(validated_data)

    data = validate_session(
        event,
        data,
        instance=session,
    )

    communications = session.communications.filter(
        submission__is_withdrawn=False
    ).select_related(
        "submission",
        "presenter",
    )

    overlaps = overlapping_sessions(
        data["start_at"],
        data["end_at"],
    ).exclude(pk=session.pk)

    used_minutes = 0

    for placement in communications:
        used_minutes += placement.duration_minutes

        if placement.submission.accepted_format != data["session_type"]:
            raise ValidationError(
                "Le nouveau type est incompatible avec les communications."
            )

        if (
            data["theme"]
            and placement.submission.theme_id != data["theme"].pk
        ):
            raise ValidationError(
                "Le nouveau theme est incompatible avec les communications."
            )

        if (
            data["mode"] == "ONLINE"
            and placement.presentation_mode != "REMOTE"
        ):
            raise ValidationError(
                "Une communication exige une presence physique."
            )

        if (
            data["mode"] == "ONSITE"
            and placement.presentation_mode == "REMOTE"
        ):
            raise ValidationError(
                "Une communication exige une presentation distante."
            )

        email = placement.presenter.email

        if SessionCommunication.objects.filter(
            session__in=overlaps,
            presenter__email__iexact=email,
            submission__is_withdrawn=False,
        ).exists():
            raise ValidationError(
                f"Conflit horaire : {placement.presenter.full_name}."
            )

        if ScientificGuest.objects.filter(
            session__in=overlaps,
            email__iexact=email,
        ).exists():
            raise ValidationError(
                "Un presentateur intervient deja comme invite."
            )

    for guest in session.guests.all():

        if data["mode"] == "ONLINE" and not guest.is_remote:
            raise ValidationError(
                "Un invite exige une presence physique."
            )

        if data["mode"] == "ONSITE" and guest.is_remote:
            raise ValidationError(
                "Un invite exige une intervention distante."
            )

        if ScientificGuest.objects.filter(
            session__in=overlaps,
            email__iexact=guest.email,
        ).exists():
            raise ValidationError(
                f"Conflit horaire : {guest.full_name}."
            )

        if SessionCommunication.objects.filter(
            session__in=overlaps,
            presenter__email__iexact=guest.email,
            submission__is_withdrawn=False,
        ).exists():
            raise ValidationError(
                f"Conflit de presentation : {guest.full_name}."
            )

    available_minutes = (
        data["end_at"] - data["start_at"]
    ).total_seconds() / 60

    if used_minutes > available_minutes:
        raise ValidationError(
            "La nouvelle duree est insuffisante."
        )

    meeting_changed = (
        session.meeting_url != data["meeting_url"]
    )

    for field, value in data.items():
        setattr(session, field, value)

    after = session_snapshot(session)

    if before == after and not meeting_changed:
        return session

    session.save()

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.UPDATE,
        target_type="ScientificSession",
        target_id=str(session.pk),
        details={
            "operation": "UPDATE_SESSION",
            "reason": reason,
            "before": before,
            "after": after,
            "meeting_url_changed": meeting_changed,
        },
    )

    recipients = set(
        communications.values_list(
            "submission__submitted_by_id",
            flat=True,
        )
    )

    from django.contrib.auth import get_user_model

    User = get_user_model()

    emails = set(
        communications.values_list(
            "presenter__email",
            flat=True,
        )
    )

    emails.update(
        session.guests.values_list("email", flat=True)
    )

    for email in emails:
        recipients.update(
            User.objects.filter(
                email__iexact=email,
                is_active=True,
            ).values_list("pk", flat=True)
        )

    if session.chair_id:
        recipients.add(session.chair_id)

    Notification.objects.bulk_create([
        Notification(
            user_id=user_id,
            event=event,
            type="EVENT",
            title="Programme scientifique modifie",
            message=(
                f"La session '{session.title}' a ete modifiee. "
                f"Motif : {reason}. "
                "Veuillez consulter le nouveau programme."
            ),
        )
        for user_id in recipients
        if user_id
    ])

    notify_participants(session, event, reason, recipients)

    return session


def notify_participants(session, event, reason, already_notified):
    """Les inscrits en regle sont prevenus d'une modification (PR-04)."""
    from core.notifications import notify_person
    from registrations.models import Registration

    known = set(
        get_user_model().objects.filter(
            pk__in=[pk for pk in already_notified if pk]
        ).values_list("email", flat=True)
    )
    known = {email.lower() for email in known}

    for registration in Registration.objects.filter(
        event=event,
        payment_status=Registration.PaymentStatus.PAID,
    ).select_related("user"):
        if registration.email.lower() in known:
            continue
        notify_person(
            registration.email,
            user=registration.user,
            event=event,
            kind="EVENT",
            title="Programme scientifique modifie",
            message=(
                f"La session '{session.title}' a ete modifiee. "
                f"Motif : {reason}."
            ),
        )


@transaction.atomic
def publish_program(*, event_id, actor):
    from django.utils import timezone

    lock_program()

    event = get_event(event_id)

    check_program_permission(actor, event)
    check_event_status(event)

    if not event.scientific_sessions.exists():
        raise ValidationError(
            "Le programme doit contenir au moins une session."
        )

    settings, _ = ProgramSettings.objects.get_or_create(
        event=event
    )

    if settings.is_published:
        return settings

    settings.is_published = True
    settings.published_at = timezone.now()

    settings.save(update_fields=[
        "is_published",
        "published_at",
        "updated_at",
    ])

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.PUBLISH,
        target_type="ProgramSettings",
        target_id=str(settings.pk),
        details={
            "operation": "PUBLISH_PROGRAM",
            "session_count": event.scientific_sessions.count(),
        },
    )

    return settings


@transaction.atomic
def update_author_deadline(*, event_id, actor, deadline, reason):
    from django.utils import timezone

    lock_program()

    event = get_event(event_id)

    check_program_permission(actor, event)
    check_event_status(event)

    if not event.start_date:
        raise ValidationError(
            "Date de manifestation manquante."
        )

    if deadline <= timezone.now():
        raise ValidationError(
            "La date limite doit etre dans le futur."
        )

    if deadline >= event.start_date:
        raise ValidationError(
            "La date limite doit preceder la manifestation."
        )

    if event.notification_date and deadline < event.notification_date:
        raise ValidationError(
            "La date limite doit suivre la decision scientifique."
        )

    reason = str(reason or "").strip()

    if not reason:
        raise ValidationError("Motif obligatoire.")

    settings, _ = ProgramSettings.objects.get_or_create(
        event=event
    )

    previous = settings.author_registration_deadline

    settings.author_registration_deadline = deadline

    settings.save(update_fields=[
        "author_registration_deadline",
        "updated_at",
    ])

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.UPDATE,
        target_type="ProgramSettings",
        target_id=str(settings.pk),
        details={
            "operation": "UPDATE_AUTHOR_DEADLINE",
            "reason": reason,
            "before": previous.isoformat() if previous else None,
            "after": deadline.isoformat(),
        },
    )

    return settings
