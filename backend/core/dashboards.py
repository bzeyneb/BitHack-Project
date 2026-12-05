"""Tableaux de bord organisateur (TB-01), faculte (TB-02), rectorat (TB-03).

Une seule agregation par evenement : les totaux d'une faculte et du rectorat
sont des sommes de ces lignes, donc coherents par construction.
"""
from collections import Counter
from decimal import Decimal

from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import Institution
from documents.models import Attendance
from events.models import Event
from registrations.models import Payment, Registration
from submissions.models import ReviewAssignment, Submission

ZERO = Decimal("0")
INTERNATIONAL = "INTL_CONFERENCE"
NATIONAL = "NATIONAL_CONFERENCE"


def in_group(user, *names):
    return user.groups.filter(name__in=names).exists()


def subtree(root):
    """Identifiants de l'entite et de toutes ses entites filles."""
    ids, pending = {root.id}, [root.id]
    while pending:
        pending = list(
            Institution.objects.filter(parent_id__in=pending)
            .exclude(id__in=ids)
            .values_list("id", flat=True)
        )
        ids.update(pending)
    return ids


def own_institution(user, kind=None):
    profile = getattr(user, "profile", None)
    institution = profile.institution if profile else None
    if institution is None or (kind and institution.type != kind):
        raise PermissionDenied(
            "Votre profil n'est pas rattaché à l'entité attendue."
        )
    return institution


def event_row(event):
    submissions = Submission.objects.filter(event=event)
    by_status = Counter()
    for status, withdrawn in submissions.values_list("status", "is_withdrawn"):
        label = "Retirée" if withdrawn else Submission.Status(status).label
        by_status[label] += 1

    reviews = ReviewAssignment.objects.filter(submission__event=event).exclude(
        status=ReviewAssignment.Status.CONFLICT
    )
    expected = reviews.count()
    done = reviews.filter(status=ReviewAssignment.Status.COMPLETED).count()

    registrations = Registration.objects.filter(event=event)
    by_category = Counter(
        item.category.get_name_display()
        if item.category.name != "GUEST" else "Invité"
        for item in registrations.select_related("category")
    )
    payable = registrations.filter(amount__gt=0)
    paid = payable.filter(payment_status=Registration.PaymentStatus.PAID)
    revenue = sum(
        Payment.objects.filter(
            registration__event=event, status=Payment.Status.SUCCESS
        ).values_list("amount", flat=True),
        ZERO,
    )

    return {
        "id": event.id,
        "title": event.title,
        "type": event.event_type,
        "type_label": event.get_event_type_display(),
        "status": event.status,
        "status_label": event.get_status_display(),
        "entity": event.institution.name,
        "start_date": event.start_date,
        "submissions": sum(by_status.values()),
        "submissions_by_status": dict(by_status),
        "reviews_expected": expected,
        "reviews_done": done,
        "registrations": sum(by_category.values()),
        "registrations_by_category": dict(by_category),
        "payable": payable.count(),
        "paid": paid.count(),
        "present": Attendance.objects.filter(registration__event=event).count(),
        "estimated_budget": event.estimated_budget,
        "approved_budget": event.approved_budget or ZERO,
        "revenue": revenue,
    }


def rows_for(queryset):
    return [
        event_row(event)
        for event in queryset.select_related("institution").order_by(
            "start_date", "id"
        )
    ]


def rate(part, whole):
    return round(part * 100 / whole, 1) if whole else 0


def totals(rows):
    result = {
        key: sum((row[key] for row in rows), ZERO if "budget" in key
                 or key == "revenue" else 0)
        for key in (
            "submissions", "reviews_expected", "reviews_done",
            "registrations", "payable", "paid", "present",
            "estimated_budget", "approved_budget", "revenue",
        )
    }
    for key in ("submissions_by_status", "registrations_by_category"):
        merged = Counter()
        for row in rows:
            merged.update(row[key])
        result[key] = dict(merged)
    result["events"] = len(rows)
    result["events_by_status"] = dict(Counter(r["status_label"] for r in rows))
    result["international_conferences"] = sum(
        r["type"] == INTERNATIONAL for r in rows
    )
    result["national_conferences"] = sum(r["type"] == NATIONAL for r in rows)
    result["review_progress"] = rate(
        result["reviews_done"], result["reviews_expected"]
    )
    result["payment_rate"] = rate(result["paid"], result["payable"])
    return result


def respond(scope, rows, **extra):
    response = Response(
        {"scope": scope, "totals": totals(rows), "events": rows, **extra}
    )
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organizer(request):
    """A2 : ses evenements. N1 et N4 : ceux de leur departement ou labo."""
    user = request.user
    if not in_group(user, "A2", "N1", "N2", "N3", "N4"):
        raise PermissionDenied("Tableaux de bord non autorisés pour ce profil.")
    events = Event.objects.filter(organizer=user)
    if in_group(user, "N1", "N4"):
        institution = own_institution(user)
        events = events | Event.objects.filter(
            institution_id__in=subtree(institution)
        )
    return respond("Mes manifestations", rows_for(events.distinct()))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def faculty(request):
    if not in_group(request.user, "N2"):
        raise PermissionDenied("Réservé à la faculté (N2).")
    own = own_institution(request.user, Institution.InstitutionType.FACULTY)
    events = Event.objects.filter(institution_id__in=subtree(own))
    return respond(own.name, rows_for(events))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def rectorate(request):
    if not in_group(request.user, "N3"):
        raise PermissionDenied("Réservé au rectorat (N3).")
    university = own_institution(
        request.user, Institution.InstitutionType.UNIVERSITY
    )
    rows = rows_for(Event.objects.filter(institution_id__in=subtree(university)))
    faculties, covered = [], set()
    for item in Institution.objects.filter(
        parent=university, type=Institution.InstitutionType.FACULTY
    ):
        names = set(
            Institution.objects.filter(id__in=subtree(item))
            .values_list("id", flat=True)
        )
        ids = set(
            Event.objects.filter(institution_id__in=names)
            .values_list("id", flat=True)
        )
        covered |= ids
        faculties.append(
            {"name": item.name, **totals([r for r in rows if r["id"] in ids])}
        )
    others = [r for r in rows if r["id"] not in covered]
    if others:
        faculties.append({"name": "Rectorat et autres entités", **totals(others)})
    return respond(university.name, rows, faculties=faculties)
