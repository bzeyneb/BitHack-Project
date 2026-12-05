"""Comite d'organisation (EV-06) et droits par role."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import AuditLog, Notification
from registrations.models import Registration, RegistrationCategory

from .models import Event, OrganisationMember

Role = OrganisationMember.Role


def member_role(user, event):
    return OrganisationMember.objects.filter(
        event=event, user=user
    ).values_list("role", flat=True).first()


def row(member):
    return {
        "id": member.id,
        "name": member.user.get_full_name() or member.user.username,
        "username": member.user.username,
        "role": member.role,
        "role_label": member.get_role_display(),
    }


def register_volunteer(event, user):
    """RG-09 : le benevole est inscrit gratuitement."""
    if not user.email or Registration.objects.filter(
        event=event, email__iexact=user.email
    ).exists():
        return
    category, _ = RegistrationCategory.objects.get_or_create(
        event=event, name="VOLUNTEER",
        defaults={"price": 0, "is_active": False},
    )
    profile = getattr(user, "profile", None)
    Registration.objects.create(
        event=event, user=user, email=user.email,
        full_name=user.get_full_name() or user.username,
        institution=getattr(profile, "institution", None),
        category=category, amount=0,
        payment_status=Registration.PaymentStatus.PAID,
    )


class MemberSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=254)
    role = serializers.ChoiceField(choices=Role.choices)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def members(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    organizer = event.organizer_id == request.user.id
    if not organizer and not member_role(request.user, event):
        raise PermissionDenied("Réservé à l'organisation de cet événement.")
    if request.method == "POST":
        if not organizer:
            raise PermissionDenied("Seul l'organisateur compose le comité.")
        serializer = MemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data["username"].strip()
        user = get_user_model().objects.filter(
            Q(username__iexact=name) | Q(email__iexact=name), is_active=True
        ).first()
        if user is None:
            raise serializers.ValidationError({"username": "Compte introuvable."})
        role = serializer.validated_data["role"]
        member, _ = OrganisationMember.objects.update_or_create(
            event=event, user=user, defaults={"role": role}
        )
        if role == Role.VOLUNTEER:
            register_volunteer(event, user)
        Notification.objects.create(
            user=user, event=event,
            type=Notification.NotificationType.INVITATION,
            title="Comité d'organisation",
            message=f"Vous êtes {member.get_role_display().lower()} de « {event.title} ».",
        )
        AuditLog.objects.create(
            actor=request.user, event=event, action=AuditLog.Action.INVITE,
            target_type="OrganisationMember", target_id=str(member.pk),
            details={"role": role},
        )
    return Response({
        "can_manage": organizer,
        "members": [
            row(m) for m in event.organisation_members.select_related("user")
        ],
    })


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def remove(request, event_id, member_id):
    member = get_object_or_404(
        OrganisationMember, pk=member_id, event_id=event_id
    )
    if member.event.organizer_id != request.user.id:
        raise PermissionDenied("Seul l'organisateur compose le comité.")
    AuditLog.objects.create(
        actor=request.user, event=member.event, action=AuditLog.Action.DELETE,
        target_type="OrganisationMember", target_id=str(member.pk),
        details={"role": member.role},
    )
    member.delete()
    return Response(status=204)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def payments(request, event_id):
    """Seuls l'organisateur et le tresorier voient les paiements."""
    event = get_object_or_404(Event, pk=event_id)
    if (
        event.organizer_id != request.user.id
        and member_role(request.user, event) != Role.TREASURER
    ):
        raise PermissionDenied("Réservé à l'organisateur et au trésorier.")
    return Response([
        {
            "full_name": r.full_name,
            "amount": str(r.amount),
            "payment_status": r.get_payment_status_display(),
        }
        for r in Registration.objects.filter(
            event=event, amount__gt=0
        ).order_by("full_name")
    ])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_events(request):
    events = Event.objects.filter(
        Q(organizer=request.user)
        | Q(organisation_members__user=request.user)
    ).distinct().order_by("title")
    return Response([{"id": e.id, "title": e.title} for e in events])
