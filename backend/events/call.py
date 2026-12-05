"""Reglage de l'appel a communications par l'organisateur (CO-01)."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.models import AuditLog
from submissions.models import Review

from .models import Event, Theme
from .permissions import IsEventOrganizer

DATES = (
    "submission_start", "submission_deadline",
    "review_deadline", "notification_date",
)


class CriterionSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    weight = serializers.IntegerField(min_value=1, max_value=100)


class CallSerializer(serializers.Serializer):
    submission_start = serializers.DateTimeField()
    submission_deadline = serializers.DateTimeField()
    review_deadline = serializers.DateTimeField()
    notification_date = serializers.DateTimeField()
    submission_instructions = serializers.CharField(
        allow_blank=True, max_length=5000
    )
    themes = serializers.ListField(
        child=serializers.CharField(max_length=255), min_length=1
    )
    review_criteria = CriterionSerializer(many=True, allow_empty=False)
    reason = serializers.CharField(max_length=500)

    def validate(self, data):
        values = [data[name] for name in DATES]
        if values != sorted(values):
            raise serializers.ValidationError(
                "Ordre attendu : ouverture, clôture, fin d'évaluation, notification."
            )
        names = [item["name"] for item in data["review_criteria"]]
        if len(set(names)) != len(names):
            raise serializers.ValidationError("Deux critères portent le même nom.")
        return data


def current(event):
    return {
        **{name: getattr(event, name) for name in DATES},
        "submission_instructions": event.submission_instructions,
        "themes": list(event.themes.values_list("name", flat=True)),
        "review_criteria": event.review_criteria,
    }


@api_view(["GET", "PUT"])
@permission_classes([IsEventOrganizer])
@transaction.atomic
def call_settings(request, event_id):
    event = get_object_or_404(
        Event.objects.select_for_update(), pk=event_id, organizer=request.user
    )
    if request.method == "GET":
        return Response(current(event))

    serializer = CallSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    criteria = [dict(item) for item in data["review_criteria"]]
    if criteria != event.review_criteria and Review.objects.filter(
        assignment__submission__event=event
    ).exists():
        raise serializers.ValidationError({
            "review_criteria": "Des évaluations existent : critères figés."
        })

    wanted = {" ".join(name.split()) for name in data["themes"]}
    for theme in event.themes.exclude(name__in=wanted):
        if theme.submissions.exists() or theme.scientific_sessions.exists():
            raise serializers.ValidationError({
                "themes": f"Le thème « {theme.name} » est déjà utilisé."
            })
        theme.delete()
    for name in wanted:
        Theme.objects.get_or_create(event=event, name=name)

    for name in DATES:
        setattr(event, name, data[name])
    event.submission_instructions = data["submission_instructions"]
    event.review_criteria = criteria
    event.save()
    AuditLog.objects.create(
        actor=request.user,
        event=event,
        action=AuditLog.Action.UPDATE,
        target_type="CallForPapers",
        target_id=str(event.pk),
        details={"reason": data["reason"]},
    )
    return Response(current(event))
