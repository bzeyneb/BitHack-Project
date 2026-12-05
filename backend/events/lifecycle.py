"""Bonus : annulation, report et edition suivante d'une manifestation."""
from uuid import uuid4

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.models import AuditLog, Notification
from core.notifications import notify_person, notify_users
from payments_api.models import EventCapacity
from registrations.models import RegistrationCategory

from . import rooms
from .models import Event, Theme
from .permissions import IsEventOrganizer

CLOSED = (Event.Status.DRAFT, Event.Status.CANCELLED, Event.Status.COMPLETED)


class ChangeSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["CANCEL", "POSTPONE"])
    reason = serializers.CharField(max_length=500)
    start_date = serializers.DateTimeField(required=False)

    def validate(self, attrs):
        if attrs["action"] == "POSTPONE":
            start = attrs.get("start_date")
            if not start or start <= timezone.now():
                raise serializers.ValidationError(
                    {"start_date": "Indiquez une nouvelle date de début à venir."}
                )
        return attrs


class EditionSerializer(serializers.Serializer):
    start_date = serializers.DateTimeField()
    end_date = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["start_date"] <= timezone.now():
            raise serializers.ValidationError(
                {"start_date": "La nouvelle édition doit être à venir."}
            )
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError(
                {"end_date": "La fin précède le début."}
            )
        return attrs


def inform(event, title, message):
    """Inscrits, auteurs et comites : chacun recoit un seul message."""
    kind = Notification.NotificationType.EVENT
    seen = set()
    for registration in event.registrations.select_related("user"):
        seen.add(registration.email.lower())
        notify_person(
            registration.email, user=registration.user, event=event,
            kind=kind, title=title, message=message,
            name=registration.full_name,
        )
    users = {s.submitted_by for s in event.submissions.select_related("submitted_by")}
    users |= {m.user for m in event.committee_members.select_related("user")}
    users |= {m.user for m in event.organisation_members.select_related("user")}
    notify_users(
        [u for u in users if u.email.lower() not in seen],
        event=event, kind=kind, title=title, message=message,
    )


def day(value):
    return timezone.localtime(value).strftime("%d/%m/%Y") if value else "?"


@api_view(["POST"])
@permission_classes([IsEventOrganizer])
@transaction.atomic
def change(request, event_id):
    event = get_object_or_404(
        Event.objects.select_for_update(), pk=event_id, organizer=request.user
    )
    if event.status in CLOSED or (event.end_date and event.end_date < timezone.now()):
        raise serializers.ValidationError(
            "Seule une manifestation soumise et non terminée peut changer."
        )
    serializer = ChangeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    before = {"status": event.status, "start": day(event.start_date)}
    if data["action"] == "CANCEL":
        event.status = Event.Status.CANCELLED
        event.save(update_fields=["status", "updated_at"])
        title = "Manifestation annulée"
        message = (
            f"« {event.title} » est annulée. Motif : {data['reason']} "
            "Les paiements déjà effectués seront traités par l'organisation."
        )
    else:
        if not event.start_date or not event.end_date:
            raise serializers.ValidationError("Cette manifestation n'a pas de dates.")
        shift = data["start_date"] - event.start_date
        start, end = data["start_date"], event.end_date + shift
        if event.room and rooms.occupied(event.room, start, end, exclude_event=event):
            raise serializers.ValidationError(
                {"start_date": f"La salle {event.room.name} est occupée à ces dates."}
            )
        event.start_date, event.end_date = start, end
        event.save(update_fields=["start_date", "end_date", "updated_at"])
        for session in event.scientific_sessions.all():
            session.start_at += shift
            session.end_at += shift
            session.save(update_fields=["start_at", "end_at", "updated_at"])
        title = "Manifestation reportée"
        message = (
            f"« {event.title} » est reportée : du {day(start)} au {day(end)}. "
            f"Motif : {data['reason']}"
        )
    inform(event, title, message)
    AuditLog.objects.create(
        actor=request.user, event=event, action=AuditLog.Action.UPDATE,
        target_type="Event", target_id=str(event.pk),
        details={
            "reason": data["reason"], "change": data["action"], "before": before,
            "after": {"status": event.status, "start": day(event.start_date)},
        },
    )
    return Response({
        "status": event.status,
        "start_date": event.start_date,
        "end_date": event.end_date,
    })


@api_view(["POST"])
@permission_classes([IsEventOrganizer])
@transaction.atomic
def new_edition(request, event_id):
    """Copie en brouillon : la nouvelle edition repasse par la validation."""
    source = get_object_or_404(Event, pk=event_id, organizer=request.user)
    serializer = EditionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    base = source.title.split(" — édition ")[0]
    title = f"{base} — édition {data['start_date'].year}"[:255]
    copied = (
        "event_type", "institution", "description", "objectives", "location",
        "format", "budget_lines", "estimated_budget",
        "submission_instructions", "reviewers_per_paper", "review_criteria",
    )
    event = Event.objects.create(
        title=title,
        slug=f"{slugify(title)[:260]}-{uuid4().hex[:8]}",
        organizer=request.user,
        start_date=data["start_date"],
        end_date=data["end_date"],
        **{name: getattr(source, name) for name in copied},
    )
    Theme.objects.bulk_create([
        Theme(event=event, name=t.name, description=t.description)
        for t in source.themes.all()
    ])
    RegistrationCategory.objects.bulk_create([
        RegistrationCategory(
            event=event, name=c.name, price=c.price,
            online_price=c.online_price, description=c.description,
            is_active=c.is_active,
        )
        for c in source.registration_categories.all()
    ])
    capacity = EventCapacity.objects.filter(event=source).first()
    if capacity:
        EventCapacity.objects.create(
            event=event, onsite_capacity=capacity.onsite_capacity
        )
    AuditLog.objects.create(
        actor=request.user, event=event, action=AuditLog.Action.CREATE,
        target_type="Event", target_id=str(event.pk),
        details={"edition_of": source.pk},
    )
    return Response({"id": event.pk, "title": event.title}, status=201)
