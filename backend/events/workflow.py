"""Circuit de validation (EV-03), delai minimal (RG-14), chevauchement (RG-15)."""
from django.utils import timezone

from accounts.models import Institution

from .models import CalendarPeriod, Event, EventTypeRule

PENDING = {
    "N1": Event.Status.PENDING_N1,
    "N2": Event.Status.PENDING_N2,
    "N3": Event.Status.PENDING_N3,
}
WIDE_SCOPES = (
    EventTypeRule.Scope.INTERNATIONAL,
    EventTypeRule.Scope.NATIONAL,
)


def rule_for(event):
    return EventTypeRule.objects.filter(
        code=event.event_type, is_active=True
    ).first()


def deposit_error(event):
    rule = rule_for(event)
    if rule is None:
        return {"event_type": "Ce type ne figure pas dans la liste du rectorat."}
    if not event.start_date:
        return None
    days = (
        timezone.localdate(event.start_date) - timezone.localdate()
    ).days
    if days < rule.min_days:
        return {
            "start_date": (
                f"Dépôt trop tardif (RG-14) : {rule.min_days} jours au moins "
                f"avant la manifestation, il en reste {max(days, 0)}."
            )
        }
    return None


def first_level(event):
    kinds = Institution.InstitutionType
    entity = event.institution
    if entity.type == kinds.UNIVERSITY:
        return "N3"
    if entity.type == kinds.FACULTY:
        return "N2"
    own_role = {kinds.DEPARTMENT: "N1", kinds.LABORATORY: "N4"}.get(entity.type)
    if own_role is None:
        return "N2"
    profile = getattr(event.organizer, "profile", None)
    # Le responsable de l'entite qui organise porte lui-meme le niveau N1/N4.
    if (
        profile
        and profile.institution_id == entity.id
        and event.organizer.groups.filter(name=own_role).exists()
    ):
        return "N2"
    return "N1"


def next_level(event, level):
    if level == "N1":
        return "N2"
    if level == "N2":
        rule = rule_for(event)
        return "N3" if rule is None or rule.reaches_rectorate else None
    return None


def circuit(event):
    levels = [first_level(event)]
    while (following := next_level(event, levels[-1])) is not None:
        levels.append(following)
    return levels


def faculty_of(entity):
    seen = set()
    while entity and entity.id not in seen:
        if entity.type == Institution.InstitutionType.FACULTY:
            return entity
        seen.add(entity.id)
        entity = entity.parent
    return None


def overlapping_events(event):
    """Autres evenements nationaux ou internationaux de la meme faculte."""
    rule = rule_for(event)
    faculty = faculty_of(event.institution)
    if (
        rule is None or rule.scope not in WIDE_SCOPES or faculty is None
        or not event.start_date or not event.end_date
    ):
        return []
    codes = EventTypeRule.objects.filter(scope__in=WIDE_SCOPES).values_list(
        "code", flat=True
    )
    others = (
        Event.objects.filter(
            event_type__in=codes,
            start_date__lte=event.end_date,
            end_date__gte=event.start_date,
        )
        .exclude(pk=event.pk)
        .exclude(status=Event.Status.CANCELLED)
        .select_related("institution__parent")
    )
    return [
        other for other in others
        if getattr(faculty_of(other.institution), "id", None) == faculty.id
    ]


def warnings_for(event):
    return [
        f"Chevauchement de dates (RG-15) avec « {other.title} »."
        for other in overlapping_events(event)
    ]


def calendar_warnings(start, end):
    """RG-03 : jours feries, vacances et examens. start et end : dates."""
    if not start or not end:
        return []
    return [
        f"Calendrier (RG-03) : {item.get_kind_display().lower()} « {item.label} » "
        f"du {item.start_date:%d/%m/%Y} au {item.end_date:%d/%m/%Y}."
        for item in CalendarPeriod.objects.filter(
            start_date__lte=end, end_date__gte=start
        )
    ]


def all_warnings(event):
    dates = [
        timezone.localdate(value) if value else None
        for value in (event.start_date, event.end_date)
    ]
    return calendar_warnings(*dates) + warnings_for(event)


def allowed_entities(user):
    """Entite du profil et entites dont elle depend."""
    profile = getattr(user, "profile", None)
    entity = getattr(profile, "institution", None)
    found = []
    while entity and entity not in found:
        found.append(entity)
        entity = entity.parent
    return found
