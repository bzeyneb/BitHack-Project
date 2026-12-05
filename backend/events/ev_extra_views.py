"""
EV-04 (chevauchement + agenda interne), EV-06 (comité d'organisation, rôles RG-17,
bénévoles, scan badge), EV-08 (salles, R13 simulée), EV-09 (duplication),
EV-10 (annulation / report + notifications).
"""
import uuid

from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.utils.text import slugify

from django.contrib.auth import get_user_model
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import Institution
from .models import (
    Event, Theme, EventBudgetItem, CommitteeMember, Room,
    OrganizingMember, EventCheckIn,
)

User = get_user_model()

STAFF_GROUPS = ["A2", "N1", "N2", "N3", "N4"]
ACTIVE_STATUSES = [
    Event.Status.PENDING_N1, Event.Status.PENDING_N4,
    Event.Status.PENDING_N2, Event.Status.PENDING_N3,
    Event.Status.PUBLISHED,
]


def err(message, code=400, **extra):
    return Response({"error": message, **extra}, status=code)


def is_staff(user):
    return user.groups.filter(name__in=STAFF_GROUPS).exists()


def own_event(request, event_id):
    return get_object_or_404(
        Event.objects.select_related("institution"),
        pk=event_id, organizer=request.user,
    )


# ==========================================
# Helpers
# ==========================================

def ancestors_or_self(institution):
    chain, seen = [], set()
    while institution and institution.pk not in seen:
        chain.append(institution)
        seen.add(institution.pk)
        institution = institution.parent
    return chain


def faculty_of(institution):
    for inst in ancestors_or_self(institution):
        if inst.type == Institution.InstitutionType.FACULTY:
            return inst
    return None


def overlaps_for(institution, start, end, exclude_pk=None):
    """RG-15 : manifestations de la même faculté sur les mêmes dates."""
    faculty = faculty_of(institution)
    if not faculty or not start or not end:
        return []
    ids = {faculty.pk}
    frontier = [faculty.pk]
    while frontier:
        children = list(
            Institution.objects.filter(parent_id__in=frontier)
            .values_list("pk", flat=True)
        )
        children = [c for c in children if c not in ids]
        ids.update(children)
        frontier = children
    qs = Event.objects.filter(
        institution_id__in=ids,
        status__in=ACTIVE_STATUSES,
        start_date__lte=end,
        end_date__gte=start,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return [
        {
            "id": e.pk,
            "title": e.title,
            "event_type": e.event_type,
            "status": e.status,
            "start_date": e.start_date,
            "end_date": e.end_date,
            "message": (
                f"Attention : « {e.title} » a lieu sur les mêmes dates "
                f"dans la même faculté."
            ),
        }
        for e in qs.order_by("start_date")
    ]


def event_overlaps(event):
    return overlaps_for(event.institution, event.start_date, event.end_date, event.pk)


def room_conflicts(room, start, end, exclude_pk=None):
    if not room or not start or not end:
        return []
    qs = Event.objects.filter(
        room=room, status__in=ACTIVE_STATUSES,
        start_date__lte=end, end_date__gte=start,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return list(qs)


def room_available(room, start, end, exclude_pk=None):
    return not room_conflicts(room, start, end, exclude_pk)


def room_dict(room, start=None, end=None, exclude_pk=None):
    return {
        "id": room.pk,
        "name": room.name,
        "capacity": room.capacity,
        "source": room.source,
        "source_label": room.get_source_display(),
        "institution": room.institution_id,
        "available": room_available(room, start, end, exclude_pk),
    }


def room_allowed_for(room, event):
    if not room.is_active:
        return False
    if room.source == Room.Source.R13:
        return True
    allowed = {i.pk for i in ancestors_or_self(event.institution)}
    return room.institution_id in allowed


def notify_stakeholders(event, title, message):
    """Notifie chaque personne concernée UNE seule fois (inscrits, auteurs, évaluateurs)."""
    from core.models import Notification

    recipients = {}  # clé = email en minuscules (ou "user:<id>") -> {user, email}

    def add(email, user=None):
        email = (email or (user.email if user else "") or "").strip().lower()
        key = email or (f"user:{user.pk}" if user else None)
        if not key:
            return
        entry = recipients.setdefault(key, {"user": None, "email": email})
        if user and not entry["user"]:
            entry["user"] = user

    from registrations.models import Registration
    from submissions.models import SubmissionAuthor, ReviewAssignment

    for r in Registration.objects.filter(event=event).select_related("user"):
        add(r.email, r.user)
    for a in SubmissionAuthor.objects.filter(submission__event=event):
        add(a.email)
    reviewers = CommitteeMember.objects.filter(event=event).select_related("user")
    for m in reviewers:
        add(m.user.email, m.user)
    for ra in ReviewAssignment.objects.filter(
        submission__event=event
    ).select_related("reviewer__user"):
        add(ra.reviewer.user.email, ra.reviewer.user)

    # Rattacher les comptes existants aux emails (une notification par compte)
    for key, entry in list(recipients.items()):
        if not entry["user"] and entry["email"]:
            entry["user"] = User.objects.filter(email__iexact=entry["email"]).first()

    notified_users, mailed = set(), set()
    count = 0
    for entry in recipients.values():
        user = entry["user"]
        if user and user.pk not in notified_users:
            Notification.objects.create(
                user=user, event=event, type=Notification.NotificationType.EVENT,
                title=title, message=message,
            )
            notified_users.add(user.pk)
        if entry["email"] and entry["email"] not in mailed:
            send_mail(title, message, None, [entry["email"]], fail_silently=True)
            mailed.add(entry["email"])
        count += 1
    return count


# ==========================================
# EV-04 : chevauchement + agenda interne
# ==========================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def overlap_warnings(request):
    """?event_id=  ou  ?start_date=&end_date= (dates ISO)."""
    event_id = request.query_params.get("event_id")
    if event_id:
        event = get_object_or_404(Event, pk=event_id)
        if event.organizer_id != request.user.id and not is_staff(request.user):
            return err("Accès refusé.", 403)
        warnings = event_overlaps(event)
    else:
        start = parse_datetime(request.query_params.get("start_date", "")) or None
        end = parse_datetime(request.query_params.get("end_date", "")) or None
        if not start:
            d = parse_date(request.query_params.get("start_date", ""))
            start = timezone.make_aware(timezone.datetime.combine(d, timezone.datetime.min.time())) if d else None
        if not end:
            d = parse_date(request.query_params.get("end_date", ""))
            end = timezone.make_aware(timezone.datetime.combine(d, timezone.datetime.max.time())) if d else None
        profile = getattr(request.user, "profile", None)
        if not start or not end or not profile or not profile.institution:
            return err("Dates valides et institution requises.")
        warnings = overlaps_for(profile.institution, start, end)
    return Response({"has_overlap": bool(warnings), "warnings": warnings})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def internal_agenda(request):
    """Vue interne : événements en validation + publiés. Filtres faculty, type, from, to."""
    if not is_staff(request.user):
        return err("Accès réservé au personnel.", 403)
    qs = Event.objects.filter(status__in=ACTIVE_STATUSES).select_related("institution")
    p = request.query_params
    if p.get("type"):
        qs = qs.filter(event_type=p["type"])
    if p.get("status"):
        qs = qs.filter(status=p["status"])
    if p.get("from"):
        d = parse_date(p["from"])
        if d:
            qs = qs.filter(end_date__date__gte=d)
    if p.get("to"):
        d = parse_date(p["to"])
        if d:
            qs = qs.filter(start_date__date__lte=d)
    data = []
    faculty_filter = p.get("faculty")
    for e in qs.order_by("start_date"):
        fac = faculty_of(e.institution)
        if faculty_filter and str(fac.pk if fac else "") != str(faculty_filter):
            continue
        ov = event_overlaps(e)
        data.append({
            "id": e.pk, "title": e.title, "event_type": e.event_type,
            "event_type_label": e.get_event_type_display(),
            "status": e.status, "status_label": e.get_status_display(),
            "start_date": e.start_date, "end_date": e.end_date,
            "location": e.location,
            "faculty": fac.pk if fac else None,
            "faculty_name": fac.name if fac else "",
            "has_overlap": bool(ov), "overlaps": [o["id"] for o in ov],
        })
    return Response(data)


# ==========================================
# EV-08 : salles
# ==========================================

R13_MOCK_ROOMS = [
    {"id": "R13-AMPHI-A", "name": "Amphithéâtre A (R13)", "capacity": 400},
    {"id": "R13-AMPHI-B", "name": "Amphithéâtre B (R13)", "capacity": 250},
    {"id": "R13-CONF-1", "name": "Salle de conférences 1 (R13)", "capacity": 120},
    {"id": "R13-CONF-2", "name": "Salle de conférences 2 (R13)", "capacity": 80},
    {"id": "R13-ATELIER-1", "name": "Salle d'atelier 1 (R13)", "capacity": 40},
]


def _range(request):
    start = parse_datetime(request.query_params.get("start_date", ""))
    end = parse_datetime(request.query_params.get("end_date", ""))
    return start, end


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def r13_rooms(request):
    """API R13 simulée : salles mutualisées de l'université."""
    start, end = _range(request)
    exclude = request.query_params.get("event_id")
    rooms = []
    for item in R13_MOCK_ROOMS:
        room, _ = Room.objects.get_or_create(
            source=Room.Source.R13, external_id=item["id"],
            defaults={"name": item["name"], "capacity": item["capacity"]},
        )
        rooms.append(room_dict(room, start, end, exclude))
    return Response(rooms)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def entity_rooms(request):
    """Salles de l'entité organisatrice (et de ses parents)."""
    profile = getattr(request.user, "profile", None)
    if not profile or not profile.institution:
        return err("Votre profil doit être associé à une institution.")
    ids = [i.pk for i in ancestors_or_self(profile.institution)]
    start, end = _range(request)
    exclude = request.query_params.get("event_id")
    rooms = Room.objects.filter(
        institution_id__in=ids, source=Room.Source.LOCAL, is_active=True
    )
    return Response([room_dict(r, start, end, exclude) for r in rooms])


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def set_room(request, event_id):
    """Body : {"room_id": 3}  ou {"room_id": null} pour retirer la salle."""
    event = own_event(request, event_id)
    if event.status != Event.Status.DRAFT:
        return err("La salle ne peut être modifiée que sur un brouillon.")
    room_id = request.data.get("room_id")
    if room_id in (None, ""):
        event.room = None
        event.save(update_fields=["room", "updated_at"])
        return Response({"room": None, "location": event.location})
    room = get_object_or_404(Room, pk=room_id)
    if not room_allowed_for(room, event):
        return err("Cette salle n'appartient pas à votre entité.")
    if not event.start_date or not event.end_date:
        return err("Renseignez d'abord les dates de la manifestation.")
    conflicts = room_conflicts(room, event.start_date, event.end_date, event.pk)
    if conflicts:
        return err(
            f"Salle déjà occupée sur ces dates par « {conflicts[0].title} ».",
            409,
        )
    event.room = room
    event.location = room.name
    event.save(update_fields=["room", "location", "updated_at"])
    return Response({"room": room_dict(room, event.start_date, event.end_date, event.pk),
                     "location": event.location})


# ==========================================
# EV-06 : comité d'organisation
# ==========================================

def _member_dict(m):
    return {
        "id": m.pk, "user": m.user_id,
        "username": m.user.username,
        "full_name": m.user.get_full_name() or m.user.username,
        "email": m.user.email,
        "role": m.role, "role_label": m.get_role_display(),
        "scopes": m.scopes,
    }


def _find_user(data):
    ident = (data.get("email") or data.get("username") or "").strip()
    if not ident:
        return None
    return (User.objects.filter(email__iexact=ident).first()
            or User.objects.filter(username__iexact=ident).first())


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def organizing_members(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    is_owner = event.organizer_id == request.user.id
    if request.method == "GET":
        me = OrganizingMember.objects.filter(event=event, user=request.user).first()
        if not is_owner and not (me and "team" in me.scopes):
            return err("Accès refusé.", 403)
        members = event.organizing_members.select_related("user")
        return Response({
            "roles": [{"value": v, "label": l, "scopes": OrganizingMember.SCOPES[v]}
                      for v, l in OrganizingMember.Role.choices],
            "members": [_member_dict(m) for m in members],
        })
    if not is_owner:
        return err("Seul l'organisateur peut modifier le comité.", 403)
    if event.status in (Event.Status.CANCELLED, Event.Status.COMPLETED):
        return err("Manifestation terminée ou annulée.")
    role = request.data.get("role", OrganizingMember.Role.VOLUNTEER)
    if role not in OrganizingMember.Role.values:
        return err("Rôle invalide.")
    user = _find_user(request.data)
    if not user:
        return err("Utilisateur introuvable (email ou nom d'utilisateur).", 404)
    if OrganizingMember.objects.filter(event=event, user=user).exists():
        return err("Cette personne fait déjà partie du comité.", 409)
    m = OrganizingMember.objects.create(event=event, user=user, role=role)
    return Response(_member_dict(m), status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def organizing_member_detail(request, event_id, member_id):
    event = own_event(request, event_id)
    m = get_object_or_404(OrganizingMember, pk=member_id, event=event)
    if request.method == "DELETE":
        m.delete()
        return Response(status=204)
    role = request.data.get("role")
    if role not in OrganizingMember.Role.values:
        return err("Rôle invalide.")
    m.role = role
    m.save(update_fields=["role"])
    return Response(_member_dict(m))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_organizing(request):
    """Espace de chaque membre : uniquement ce que son rôle autorise (RG-17)."""
    from registrations.models import Registration
    out = []
    for m in OrganizingMember.objects.filter(user=request.user).select_related("event"):
        e, sc = m.event, m.scopes
        item = {
            "event_id": e.pk, "title": e.title, "status": e.status,
            "role": m.role, "role_label": m.get_role_display(), "scopes": sc,
        }
        if "info" in sc:
            item["info"] = {"description": e.description, "objectives": e.objectives,
                            "start_date": e.start_date, "end_date": e.end_date,
                            "location": e.location}
        if "budget" in sc:
            item["budget"] = {
                "estimated_budget": e.estimated_budget,
                "approved_budget": e.approved_budget,
                "budget_code": e.budget_code,
                "items": [{"label": b.label, "amount": b.amount} for b in e.budget_items.all()],
            }
        if "logistics" in sc:
            item["logistics"] = {"location": e.location,
                                 "room": e.room.name if e.room else None,
                                 "capacity": e.room.capacity if e.room else None}
        if "registrations" in sc:
            qs = Registration.objects.filter(event=e)
            item["registrations"] = {"total": qs.count(),
                                     "paid": qs.filter(payment_status="PAID").count()}
        if "checkin" in sc:
            item["checkin"] = {"scanned": e.check_ins.count(),
                               "can_scan": e.status == Event.Status.PUBLISHED}
        if "team" in sc:
            item["team"] = [_member_dict(x) for x in e.organizing_members.select_related("user")]
        out.append(item)
    return Response(out)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def checkin_scan(request, event_id):
    """POST {"reference": "<uuid du badge>"}. Réservé à l'organisateur et aux rôles
    ayant la portée 'checkin' (bénévole, accueil, président)."""
    from registrations.models import Registration
    event = get_object_or_404(Event, pk=event_id)
    is_owner = event.organizer_id == request.user.id
    me = OrganizingMember.objects.filter(event=event, user=request.user).first()
    if not is_owner and not (me and "checkin" in me.scopes):
        return err("Vous n'avez pas le droit de scanner les badges.", 403)
    if request.method == "GET":
        return Response({
            "scanned": event.check_ins.count(),
            "registered": Registration.objects.filter(event=event, payment_status="PAID").count(),
            "recent": [{"name": c.registration.full_name, "scanned_at": c.scanned_at}
                       for c in event.check_ins.select_related("registration")[:20]],
        })
    if event.status != Event.Status.PUBLISHED:
        return err("La manifestation n'est pas ouverte.")
    try:
        ref = uuid.UUID(str(request.data.get("reference", "")).strip())
    except ValueError:
        return err("Badge invalide.")
    reg = Registration.objects.filter(reference=ref, event=event).first()
    if not reg:
        return err("Badge inconnu pour cette manifestation.", 404)
    if reg.payment_status != "PAID":
        return err("Inscription non payée.", 402, name=reg.full_name)
    ci, created = EventCheckIn.objects.get_or_create(
        registration=reg, defaults={"event": event, "scanned_by": request.user})
    if not created:
        return err("Badge déjà scanné.", 409, name=reg.full_name, scanned_at=ci.scanned_at)
    return Response({"ok": True, "name": reg.full_name,
                     "category": reg.category.get_name_display()}, status=201)


# ==========================================
# EV-09 : édition récurrente
# ==========================================

@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def duplicate_event(request, event_id):
    """Body facultatif : {"title", "start_date", "end_date"} (ISO)."""
    from registrations.models import RegistrationCategory
    src = own_event(request, event_id)
    start = end = None
    if request.data.get("start_date") or request.data.get("end_date"):
        start = parse_datetime(str(request.data.get("start_date", "")))
        end = parse_datetime(str(request.data.get("end_date", "")))
        if not start or not end or end < start:
            return err("Dates invalides pour la nouvelle édition.")
    title = (request.data.get("title") or f"{src.title} (nouvelle édition)").strip()[:255]
    new = Event.objects.create(
        title=title,
        slug=f"{(slugify(title) or 'manifestation')[:240]}-{uuid.uuid4().hex}",
        event_type=src.event_type, scope=src.scope, format=src.format,
        organizer=request.user, institution=src.institution,
        description=src.description, objectives=src.objectives,
        location=src.location if not src.room_id else "",
        start_date=start, end_date=end,
        estimated_budget=src.estimated_budget,
        submission_instructions=src.submission_instructions,
        reviewers_per_paper=src.reviewers_per_paper,
        review_criteria=src.review_criteria,
        status=Event.Status.DRAFT,          # repasse par le circuit de validation
        previous_edition=src,
    )
    Theme.objects.bulk_create([Theme(event=new, name=t.name, description=t.description)
                               for t in src.themes.all()])
    EventBudgetItem.objects.bulk_create([EventBudgetItem(event=new, label=b.label, amount=b.amount)
                                         for b in src.budget_items.all()])
    RegistrationCategory.objects.bulk_create([
        RegistrationCategory(event=new, name=c.name, price=c.price,
                             description=c.description, is_active=c.is_active)
        for c in src.registration_categories.all()])
    CommitteeMember.objects.bulk_create([
        CommitteeMember(event=new, user=m.user, affiliation=m.affiliation, role=m.role,
                        expertise=m.expertise,
                        invitation_status=CommitteeMember.InvitationStatus.PENDING)
        for m in src.committee_members.all()])
    OrganizingMember.objects.bulk_create([
        OrganizingMember(event=new, user=m.user, role=m.role)
        for m in src.organizing_members.all()])
    return Response({"id": new.pk, "title": new.title, "status": new.status,
                     "previous_edition": src.pk}, status=201)


# ==========================================
# EV-10 : annulation / report
# ==========================================

CANCELLABLE = [Event.Status.PUBLISHED, Event.Status.PENDING_N1, Event.Status.PENDING_N4,
               Event.Status.PENDING_N2, Event.Status.PENDING_N3]


def fmt(d):
    return timezone.localtime(d).strftime("%d/%m/%Y %H:%M") if d else "—"


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cancel_event(request, event_id):
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id,
                              organizer=request.user)
    reason = (request.data.get("reason") or "").strip()
    if not reason:
        return err("Le motif d'annulation est obligatoire.")
    if event.status not in CANCELLABLE:
        return err("Cette manifestation ne peut pas être annulée dans son état actuel.")
    event.status = Event.Status.CANCELLED
    event.cancellation_reason = reason
    event.cancelled_at = timezone.now()
    event.save(update_fields=["status", "cancellation_reason", "cancelled_at", "updated_at"])
    n = notify_stakeholders(
        event, f"Annulation : {event.title}",
        f"La manifestation « {event.title} » prévue le {fmt(event.start_date)} est annulée.\n"
        f"Motif : {reason}")
    return Response({"status": event.status, "notified": n})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def postpone_event(request, event_id):
    """Body : {"start_date", "end_date", "reason"}."""
    event = get_object_or_404(Event.objects.select_for_update(), pk=event_id,
                              organizer=request.user)
    reason = (request.data.get("reason") or "").strip()
    start = parse_datetime(str(request.data.get("start_date", "")))
    end = parse_datetime(str(request.data.get("end_date", "")))
    if not reason:
        return err("Le motif du report est obligatoire.")
    if not start or not end or end < start:
        return err("Nouvelles dates invalides.")
    if start <= timezone.now():
        return err("La nouvelle date de début doit être dans le futur.")
    if event.status != Event.Status.PUBLISHED:
        return err("Seule une manifestation publiée peut être reportée.")
    for f in ("submission_start", "submission_deadline", "review_deadline", "notification_date"):
        v = getattr(event, f)
        if v and v > start:
            return err(f"Le calendrier scientifique ({f}) dépasse la nouvelle date de début.")
    if event.room and room_conflicts(event.room, start, end, event.pk):
        return err("La salle est déjà occupée sur les nouvelles dates.", 409)
    old_start, old_end = event.start_date, event.end_date
    if not event.original_start_date:
        event.original_start_date, event.original_end_date = old_start, old_end
    event.start_date, event.end_date = start, end
    event.postponement_reason = reason
    event.postponed_at = timezone.now()
    event.save()
    n = notify_stakeholders(
        event, f"Report : {event.title}",
        f"La manifestation « {event.title} » initialement prévue le {fmt(old_start)} "
        f"est reportée au {fmt(start)} (fin : {fmt(end)}).\nMotif : {reason}")
    return Response({"status": event.status, "start_date": event.start_date,
                     "end_date": event.end_date, "notified": n,
                     "overlaps": event_overlaps(event)})
