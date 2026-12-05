"""Agenda consolide (EV-04) et liste fixe des types (RG-02)."""
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import workflow
from .models import Event, EventTypeRule

INTERNAL_ROLES = ("A2", "A3", "N1", "N2", "N3", "N4")


@api_view(["GET"])
@permission_classes([AllowAny])
def event_types(request):
    return Response([
        {
            "code": rule.code,
            "label": rule.get_code_display(),
            "scope": rule.scope,
            "min_days": rule.min_days,
        }
        for rule in EventTypeRule.objects.filter(is_active=True)
    ])


@api_view(["GET"])
@permission_classes([AllowAny])
def agenda(request):
    user = request.user
    internal = (
        user.is_authenticated
        and user.groups.filter(name__in=INTERNAL_ROLES).exists()
    )
    published = [Event.Status.PUBLISHED, Event.Status.COMPLETED]
    visible = list(published)
    if internal:
        visible += list(workflow.PENDING.values())
    events = Event.objects.filter(status__in=visible)
    if user.is_authenticated:
        events = events | Event.objects.filter(organizer=user).exclude(
            status=Event.Status.CANCELLED
        )
    events = events.select_related(
        "institution__parent__parent", "organizer"
    ).order_by("start_date", "id")

    params = request.query_params
    start, end = parse_date(params.get("from", "")), parse_date(params.get("to", ""))
    if params.get("type"):
        events = events.filter(event_type=params["type"])
    if start:
        events = events.filter(end_date__date__gte=start)
    if end:
        events = events.filter(start_date__date__lte=end)

    items, faculties = [], {}
    for event in events.distinct():
        faculty = workflow.faculty_of(event.institution)
        if faculty:
            faculties[faculty.id] = faculty.name
        if params.get("faculty") and str(getattr(faculty, "id", "")) != params["faculty"]:
            continue
        items.append({
            "id": event.id,
            "title": event.title,
            "slug": event.slug,
            "type": event.get_event_type_display(),
            "faculty": faculty.name if faculty else "",
            "entity": event.institution.name,
            "start_date": event.start_date,
            "end_date": event.end_date,
            "status": event.get_status_display(),
            "published": event.status in published,
            # Les avertissements restent internes.
            "warnings": workflow.warnings_for(event) if internal else [],
        })
    return Response({
        "internal": internal,
        "faculties": [{"id": k, "name": v} for k, v in sorted(faculties.items(), key=lambda x: x[1])],
        "events": items,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def proposal_options(request):
    """Formulaire de proposition : entites permises et avertissements RG-03."""
    start = parse_date(request.query_params.get("start", ""))
    end = parse_date(request.query_params.get("end", "")) or start
    return Response({
        "entities": [
            {"id": e.id, "name": e.name, "type": e.get_type_display()}
            for e in workflow.allowed_entities(request.user)
        ],
        "formats": [{"code": c, "label": l} for c, l in Event.Format.choices],
        "calendar_warnings": workflow.calendar_warnings(start, end),
    })
