"""Salles : referentiel de l'entite et mock REST R13 (EV-08, RG-04)."""
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import workflow
from .models import Event, Room


def rooms_for(entity):
    """Salles de l'entite et de celles dont elle depend, plus R13."""
    ids = []
    while entity and entity.id not in ids:
        ids.append(entity.id)
        entity = entity.parent
    return Room.objects.filter(
        Q(source=Room.Source.R13) | Q(institution_id__in=ids)
    )


def externally_booked(room, start, end):
    return any(
        parse_datetime(first) < end and parse_datetime(last) > start
        for first, last in room.external_bookings
    )


def occupied(room, start, end, exclude_event=None):
    from programs.models import ScientificSession

    if externally_booked(room, start, end):
        return True
    events = Event.objects.filter(
        room=room, start_date__lt=end, end_date__gt=start
    ).exclude(status__in=[Event.Status.DRAFT, Event.Status.CANCELLED])
    sessions = ScientificSession.objects.filter(
        room__iexact=room.name, start_at__lt=end, end_at__gt=start
    ).exclude(event__status=Event.Status.CANCELLED)
    if exclude_event:
        events = events.exclude(pk=exclude_event.pk)
        sessions = sessions.exclude(event=exclude_event)
    return events.exists() or sessions.exists()


def period(request):
    start = parse_datetime(request.query_params.get("start", ""))
    end = parse_datetime(request.query_params.get("end", ""))
    if not start or not end or not start.tzinfo or not end.tzinfo or end <= start:
        raise ValidationError("Paramètres start et end (ISO 8601 avec fuseau) requis.")
    return start, end


def describe(room):
    return {
        "id": room.id, "name": room.name, "capacity": room.capacity,
        "source": room.source, "source_label": room.get_source_display(),
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def r13_rooms(request):
    return Response([describe(r) for r in Room.objects.filter(source=Room.Source.R13)])


@api_view(["GET"])
@permission_classes([AllowAny])
def r13_availability(request, room_id):
    room = get_object_or_404(Room, pk=room_id, source=Room.Source.R13)
    start, end = period(request)
    return Response({"room": room.name, "available": not occupied(room, start, end)})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def rooms(request):
    chain = workflow.allowed_entities(request.user)
    entity = chain[0] if chain else None
    wanted = request.query_params.get("entity")
    if wanted:
        entity = next((e for e in chain if str(e.id) == wanted), entity)
    start = parse_datetime(request.query_params.get("start", ""))
    end = parse_datetime(request.query_params.get("end", ""))
    dated = bool(start and end and start.tzinfo and end.tzinfo and end > start)
    return Response([
        {**describe(r), "available": not occupied(r, start, end) if dated else True}
        for r in rooms_for(entity)
    ])
