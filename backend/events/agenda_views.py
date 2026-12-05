
from django.db.models import Q
from django.utils.dateparse import parse_date
from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from accounts.models import Institution

from .models import Event
from .permissions import (
    IsEventOrganizer,
    IsN1Validator,
    IsN4Validator,
    IsN2Validator,
    IsN3Validator,
)
from .public_views import PublicEventViewSet

from .services.overlap import (
    ACTIVE_STATUSES,
    get_faculty,
    get_descendant_ids,
    build_overlap_warnings,
)


def get_public_queryset(request):
    """Réutiliser les protections du catalogue public."""

    view = PublicEventViewSet()
    view.request = request
    view.action = "agenda"

    return view.get_queryset().prefetch_related(None)


def apply_agenda_filters(queryset, request):

    faculty_id = request.query_params.get("faculty")
    event_type = request.query_params.get("event_type")
    start = request.query_params.get("start_date")
    end = request.query_params.get("end_date")

    if faculty_id:

        try:
            faculty = Institution.objects.filter(
                pk=int(faculty_id),
                type=Institution.InstitutionType.FACULTY
            ).first()

        except (ValueError, TypeError, OverflowError):
            faculty = None

        if faculty is None:
            raise ValidationError({
                "faculty": "Faculté invalide."
            })

        queryset = queryset.filter(
            institution_id__in=get_descendant_ids(faculty)
        )

    if event_type:

        if event_type not in Event.EventType.values:
            raise ValidationError({
                "event_type": "Type invalide."
            })

        queryset = queryset.filter(event_type=event_type)

    try:
        start_date = parse_date(start) if start else None
        end_date = parse_date(end) if end else None

    except ValueError:
        raise ValidationError({
            "dates": "Dates invalides."
        })

    if (start and not start_date) or (end and not end_date):
        raise ValidationError({
            "dates": "Format attendu : AAAA-MM-JJ."
        })

    if start_date and end_date and end_date < start_date:
        raise ValidationError({
            "dates": "La date de fin doit suivre la date de début."
        })

    if start_date:
        queryset = queryset.filter(
            end_date__date__gte=start_date
        )

    if end_date:
        queryset = queryset.filter(
            start_date__date__lte=end_date
        )

    return queryset.filter(
        start_date__isnull=False,
        end_date__isnull=False,
    ).order_by("start_date", "pk")


def serialize_agenda_event(event, internal=False):

    faculty = get_faculty(event.institution)

    data = {
        "id": event.pk,
        "slug": event.slug,
        "title": event.title,
        "event_type": event.event_type,
        "event_type_label": event.get_event_type_display(),
        "scope": event.scope,
        "scope_label": event.get_scope_display(),
        "format": event.format,
        "format_label": event.get_format_display(),
        "institution_id": event.institution_id,
        "institution_name": event.institution.name,
        "faculty_id": faculty.pk if faculty else None,
        "faculty_name": faculty.name if faculty else None,
        "start_date": event.start_date,
        "end_date": event.end_date,
        "location": event.location,
        "status": event.status,
        "status_label": event.get_status_display(),
    }

    if internal:
        data["overlap"] = build_overlap_warnings(
            institution=event.institution,
            scope=event.scope,
            start_date=event.start_date,
            end_date=event.end_date,
            exclude_event_id=event.pk,
        )

    return data


@api_view(["GET"])
@permission_classes([AllowAny])
def public_agenda(request):

    queryset = apply_agenda_filters(
        get_public_queryset(request),
        request
    )

    events = [
        serialize_agenda_event(event)
        for event in queryset
    ]

    return Response({
        "count": len(events),
        "events": events,
    })


@api_view(["GET"])
@permission_classes([IsEventOrganizer])
def internal_agenda(request):

    user = request.user
    profile = getattr(user, "profile", None)

    if not profile or not profile.institution:
        return Response({
            "error": "Institution non configurée."
        }, status=403)

    institution = profile.institution

    if profile.is_external:
        return Response({
            "error": "Agenda interne non accessible."
        }, status=403)

    allowed_ids = {institution.pk}

    validator_permissions = (
        IsN1Validator,
        IsN4Validator,
        IsN2Validator,
        IsN3Validator,
    )

    if any(
        permission().has_permission(request, None)
        for permission in validator_permissions
    ):
        allowed_ids = get_descendant_ids(institution)

    faculty = get_faculty(institution)

    # Les organisateurs voient aussi les manifestations
    # en validation de leur faculté pour la coordination.
    if faculty:
        allowed_ids.update(get_descendant_ids(faculty))

    public_ids = get_public_queryset(request).values("pk")

    pending_statuses = [
        value for value in ACTIVE_STATUSES
        if value != Event.Status.PUBLISHED
    ]

    queryset = Event.objects.filter(
        Q(pk__in=public_ids)
        |
        Q(
            institution_id__in=allowed_ids,
            status__in=pending_statuses
        )
        |
        Q(
            organizer=user,
            status__in=pending_statuses
        )
    ).select_related("institution")

    queryset = apply_agenda_filters(queryset, request)

    events = [
        serialize_agenda_event(
            event,
            internal=(
                event.institution_id in allowed_ids
                or event.organizer_id == user.pk
            )
        )
        for event in queryset
    ]

    return Response({
        "count": len(events),
        "events": events,
    })


@api_view(["GET"])
@permission_classes([IsEventOrganizer])
def overlap_warnings(request):

    profile = getattr(request.user, "profile", None)

    if not profile or not profile.institution or profile.is_external:
        return Response({
            "error": "Institution interne obligatoire."
        }, status=403)

    scope = request.query_params.get("scope", "")
    event_id = request.query_params.get("event_id")

    if scope not in Event.Scope.values:
        raise ValidationError({
            "scope": "Portée invalide."
        })

    try:
        start_date = parse_date(
            request.query_params.get("start_date", "")
        )

        end_date = parse_date(
            request.query_params.get("end_date", "")
        )

    except ValueError:
        start_date = None
        end_date = None

    if not start_date or not end_date:
        raise ValidationError({
            "dates": "Les deux dates sont obligatoires."
        })

    if end_date < start_date:
        raise ValidationError({
            "dates": "Date de fin invalide."
        })

    institution = profile.institution
    exclude_event_id = None

    if event_id:

        try:
            event = Event.objects.filter(
                pk=int(event_id),
                organizer=request.user
            ).select_related("institution").first()

        except (ValueError, TypeError, OverflowError):
            event = None

        if event is None:
            return Response({
                "error": "Manifestation inaccessible."
            }, status=404)

        institution = event.institution
        exclude_event_id = event.pk

    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("Africa/Algiers")

    start_datetime = datetime.combine(
        start_date, time.min, tzinfo=tz
    )

    end_datetime = datetime.combine(
        end_date, time.max, tzinfo=tz
    )

    return Response(
        build_overlap_warnings(
            institution=institution,
            scope=scope,
            start_date=start_datetime,
            end_date=end_datetime,
            exclude_event_id=exclude_event_id,
        )
    )
