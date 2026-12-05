"""Tarifs de l'organisateur, modifications journalisees (RG-09, RG-13)."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.models import AuditLog
from registrations.models import RegistrationCategory

from .models import Event
from .permissions import IsEventOrganizer

RESERVED = ("GUEST", "VOLUNTEER")


class TariffSerializer(serializers.Serializer):
    category = serializers.IntegerField()
    price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    online_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, allow_null=True
    )
    reason = serializers.CharField(max_length=500)


def snapshot(item):
    return {
        "price": str(item.price),
        "online_price": None if item.online_price is None else str(item.online_price),
    }


@api_view(["GET", "PUT"])
@permission_classes([IsEventOrganizer])
@transaction.atomic
def tariffs(request, event_id):
    event = get_object_or_404(Event, pk=event_id, organizer=request.user)
    categories = RegistrationCategory.objects.filter(event=event).exclude(
        name__in=RESERVED
    ).order_by("id")
    if request.method == "PUT":
        serializer = TariffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        item = get_object_or_404(categories, pk=data["category"])
        before = snapshot(item)
        item.price, item.online_price = data["price"], data["online_price"]
        item.save(update_fields=["price", "online_price"])
        AuditLog.objects.create(
            actor=request.user, event=event, action=AuditLog.Action.UPDATE,
            target_type="RegistrationCategory", target_id=str(item.pk),
            details={"reason": data["reason"], "before": before, "after": snapshot(item)},
        )
    return Response([
        {"id": c.id, "label": c.get_name_display(), **snapshot(c)} for c in categories
    ])
