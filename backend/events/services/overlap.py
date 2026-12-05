
from accounts.models import Institution
from events.models import Event


ACTIVE_STATUSES = (
    Event.Status.PENDING_N1,
    Event.Status.PENDING_N4,
    Event.Status.PENDING_N2,
    Event.Status.PENDING_N3,
    Event.Status.PUBLISHED,
)

CONFLICT_SCOPES = (
    Event.Scope.NATIONAL,
    Event.Scope.INTERNATIONAL,
)


def get_faculty(institution):
    """Retrouver la faculté parente d'une institution."""

    visited = set()

    while institution is not None:

        if institution.pk in visited:
            return None

        visited.add(institution.pk)

        if institution.type == Institution.InstitutionType.FACULTY:
            return institution

        institution = institution.parent

    return None


def get_descendant_ids(institution):
    """Retourner les identifiants de toute une branche."""

    ids = {institution.pk}
    pending = [institution.pk]

    while pending:

        pending = list(
            Institution.objects.filter(
                parent_id__in=pending
            ).exclude(
                pk__in=ids
            ).values_list("pk", flat=True)
        )

        ids.update(pending)

    return ids


def find_overlapping_events(
    institution,
    scope,
    start_date,
    end_date,
    exclude_event_id=None
):
    """RG-15 : détection des chevauchements."""

    if scope not in CONFLICT_SCOPES:
        return Event.objects.none()

    if not institution or not start_date or not end_date:
        return Event.objects.none()

    if end_date < start_date:
        return Event.objects.none()

    faculty = get_faculty(institution)

    if faculty is None:
        return Event.objects.none()

    institution_ids = get_descendant_ids(faculty)

    queryset = Event.objects.filter(
        institution_id__in=institution_ids,
        scope__in=CONFLICT_SCOPES,
        status__in=ACTIVE_STATUSES,
        start_date__lte=end_date,
        end_date__gte=start_date,
    ).select_related("institution")

    if exclude_event_id is not None:
        queryset = queryset.exclude(pk=exclude_event_id)

    return queryset.order_by("start_date", "pk")


def build_overlap_warnings(
    institution,
    scope,
    start_date,
    end_date,
    exclude_event_id=None
):

    conflicts = find_overlapping_events(
        institution=institution,
        scope=scope,
        start_date=start_date,
        end_date=end_date,
        exclude_event_id=exclude_event_id,
    )

    faculty = get_faculty(institution)

    warnings = [
        {
            "event_id": event.pk,
            "title": event.title,
            "event_type": event.event_type,
            "event_type_label": event.get_event_type_display(),
            "scope": event.scope,
            "scope_label": event.get_scope_display(),
            "institution_name": event.institution.name,
            "start_date": event.start_date.isoformat(),
            "end_date": event.end_date.isoformat(),
            "status": event.status,
            "message": (
                "Chevauchement avec une autre manifestation "
                "nationale ou internationale de la même faculté."
            ),
        }
        for event in conflicts
    ]

    return {
        "faculty_id": faculty.pk if faculty else None,
        "faculty_name": faculty.name if faculty else None,
        "has_conflict": bool(warnings),
        "conflict_count": len(warnings),
        "blocking": False,
        "warnings": warnings,
        "message": (
            "Attention : chevauchement de manifestations détecté."
            if warnings
            else "Aucun chevauchement détecté."
        ),
    }
