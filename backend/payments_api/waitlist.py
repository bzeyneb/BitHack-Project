"""Bonus : liste d'attente du presentiel (RG-10 reste appliquee)."""
import json

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.models import AuditLog, Notification
from core.notifications import notify_person
from events.models import Event
from events.permissions import IsEventOrganizer
from registrations.models import Registration, WaitingEntry

from .models import EventCapacity
from .views import limiter, public_categories, remaining_onsite


def refuse(message, status=400):
    return JsonResponse({"error": message}, status=status)


@csrf_exempt  # route publique, sans autorisation fondee sur la session
@require_POST
@limiter("attente", 60, 600)
def join_waitlist(request, event_id):
    try:
        body = json.loads(request.body)
        full_name = str(body.get("full_name", "")).strip()[:255]
        email = str(body.get("email", "")).strip().lower()
        validate_email(email)
    except (ValueError, AttributeError, ValidationError):
        return refuse("Nom et e-mail valides obligatoires")
    if not full_name:
        return refuse("Nom obligatoire")
    if body.get("consent") is not True:
        return refuse("Votre consentement est obligatoire")
    try:
        category = public_categories(event_id).get(id=body.get("category_id"))
    except (ValueError, TypeError, public_categories(event_id).model.DoesNotExist):
        return refuse("Categorie invalide")
    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event_id)
            if event.end_date and event.end_date < timezone.now():
                return refuse("Les inscriptions sont closes")
            if remaining_onsite(event_id) != 0:
                return refuse(
                    "Des places sont disponibles : inscrivez-vous directement", 409
                )
            if Registration.objects.filter(event=event, email__iexact=email).exists():
                return refuse("Cet email est deja inscrit", 409)
            WaitingEntry.objects.create(
                event=event, full_name=full_name, email=email,
                category=category, consent_at=timezone.now(),
            )
            position = event.waiting_list.filter(
                status=WaitingEntry.Status.WAITING
            ).count()
    except IntegrityError:
        return refuse("Cet email est deja sur la liste d'attente", 409)
    return JsonResponse({"position": position}, status=201)


def promote(event):
    """Attribue les places libres dans l'ordre d'arrivee."""
    promoted = 0
    waiting = event.waiting_list.filter(
        status=WaitingEntry.Status.WAITING
    ).select_related("category")
    for entry in waiting:
        if remaining_onsite(event.pk) == 0:
            break
        if Registration.objects.filter(event=event, email__iexact=entry.email).exists():
            entry.status = WaitingEntry.Status.CLOSED
            entry.save(update_fields=["status"])
            continue
        registration = Registration.objects.create(
            event=event, full_name=entry.full_name, email=entry.email,
            category=entry.category, amount=entry.category.price,
            consent_at=entry.consent_at,
        )
        entry.status = WaitingEntry.Status.PROMOTED
        entry.registration = registration
        entry.save(update_fields=["status", "registration"])
        notify_person(
            entry.email,
            event=event,
            kind=Notification.NotificationType.REGISTRATION,
            title="Une place s'est libérée",
            message=(
                f"Une place vous est réservée pour « {event.title} ». "
                f"Réglez {registration.amount} DA pour confirmer."
            ),
            name=entry.full_name,
            action_url=(
                f"{settings.FRONTEND_URL.rstrip('/')}"
                f"/verifier-inscription/{registration.reference}"
            ),
            action_label="Confirmer ma place",
        )
        promoted += 1
    return promoted


class CapacitySerializer(serializers.Serializer):
    onsite_capacity = serializers.IntegerField(min_value=0, max_value=100000)
    reason = serializers.CharField(max_length=500)


def state(event, promoted=0):
    capacity = EventCapacity.objects.filter(event=event).first()
    return {
        "onsite_capacity": capacity.onsite_capacity if capacity else None,
        "onsite_remaining": remaining_onsite(event.pk),
        "promoted": promoted,
        "entries": [
            {
                "full_name": e.full_name, "email": e.email,
                "category": e.category.get_name_display(),
                "status": e.get_status_display(),
            }
            for e in event.waiting_list.select_related("category")
        ],
    }


@api_view(["GET", "PUT"])
@permission_classes([IsEventOrganizer])
@transaction.atomic
def organizer_waitlist(request, event_id):
    event = get_object_or_404(
        Event.objects.select_for_update(), pk=event_id, organizer=request.user
    )
    promoted = 0
    if request.method == "PUT":
        serializer = CapacitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        taken = event.registrations.filter(
            attendance_mode=Registration.AttendanceMode.ONSITE
        ).count()
        if data["onsite_capacity"] < taken:
            raise serializers.ValidationError({
                "onsite_capacity": f"{taken} places sont déjà prises."
            })
        before = state(event)["onsite_capacity"]
        EventCapacity.objects.update_or_create(
            event=event, defaults={"onsite_capacity": data["onsite_capacity"]}
        )
        promoted = promote(event)
        AuditLog.objects.create(
            actor=request.user, event=event, action=AuditLog.Action.UPDATE,
            target_type="EventCapacity", target_id=str(event.pk),
            details={
                "reason": data["reason"], "before": before,
                "after": data["onsite_capacity"], "promoted": promoted,
            },
        )
    return Response(state(event, promoted))
