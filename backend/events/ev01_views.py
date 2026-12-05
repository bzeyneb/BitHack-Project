from django.utils.dateparse import parse_date

from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    Event,
    EventTypePolicy,
    SubmissionDelayPolicy,
    UniversityCalendarPeriod,
)

from .serializers import (
    EventTypePolicySerializer,
    SubmissionDelayPolicySerializer,
)


# ==========================================
# EV-01 : REFERENTIEL DES MANIFESTATIONS
# ==========================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def ev01_config(request):

    event_types = EventTypePolicy.objects.filter(
        is_active=True
    ).order_by("event_type")

    delays = SubmissionDelayPolicy.objects.all()

    return Response({
        "event_types": EventTypePolicySerializer(
            event_types,
            many=True
        ).data,

        "scopes": [
            {
                "value": value,
                "label": label
            }
            for value, label in Event.Scope.choices
        ],

        "formats": [
            {
                "value": value,
                "label": label
            }
            for value, label in Event.Format.choices
        ],

        "submission_delays": SubmissionDelayPolicySerializer(
            delays,
            many=True
        ).data,
    })


# ==========================================
# EV-01 : CALENDRIER UNIVERSITAIRE
# ==========================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def calendar_warnings(request):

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

        return Response({
            "error": "Les deux dates sont obligatoires et doivent être valides."
        }, status=400)

    if end_date < start_date:

        return Response({
            "error": "La date de fin doit être postérieure ou égale à la date de début."
        }, status=400)

    periods = UniversityCalendarPeriod.objects.filter(
        start_date__lte=end_date,
        end_date__gte=start_date
    )

    warnings = [
        {
            "id": period.id,
            "label": period.label,
            "kind": period.kind,
            "kind_label": period.get_kind_display(),
            "start_date": period.start_date,
            "end_date": period.end_date,
            "message": (
                f"Attention : chevauchement avec "
                f"{period.label}."
            ),
        }
        for period in periods
    ]

    configured = UniversityCalendarPeriod.objects.exists()

    return Response({
        "calendar_configured": configured,
        "has_conflict": bool(warnings),
        "warnings": warnings,
        "message": (
            "Calendrier universitaire non renseigné."
            if not configured
            else "Conflit de calendrier détecté."
            if warnings
            else "Aucun conflit détecté dans le calendrier enregistré."
        ),
    })