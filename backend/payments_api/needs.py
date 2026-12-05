"""Bonus : besoins des participants et repas."""
from collections import Counter

from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from events.models import Event, OrganisationMember
from registrations.models import Registration


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def needs(request, event_id):
    """Organisateur ou responsable logistique : repas et besoins a prevoir."""
    event = get_object_or_404(Event, pk=event_id)
    logistics = OrganisationMember.objects.filter(
        event=event, user=request.user, role=OrganisationMember.Role.LOGISTICS
    ).exists()
    if event.organizer_id != request.user.id and not logistics:
        raise PermissionDenied("Réservé à l'organisateur et à la logistique.")
    onsite = list(Registration.objects.filter(
        event=event, attendance_mode=Registration.AttendanceMode.ONSITE
    ).order_by("full_name"))
    paid = [r for r in onsite if r.payment_status == Registration.PaymentStatus.PAID]
    counts = Counter(r.diet or Registration.Diet.STANDARD for r in paid)
    response = Response({
        "meals_confirmed": len(paid),
        "meals_pending": len(onsite) - len(paid),
        "diets": [
            {"label": label, "count": counts[value]}
            for value, label in Registration.Diet.choices
        ],
        "special_needs": [
            {"full_name": r.full_name, "need": r.special_needs}
            for r in onsite if r.special_needs
        ],
    })
    response["Cache-Control"] = "private, no-store"
    return response
