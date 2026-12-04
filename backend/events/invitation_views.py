
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Event, CommitteeMember

from .committee_serializers import (
    CommitteeInvitationSerializer,
    InvitationDecisionSerializer
)


class CommitteeInvitationViewSet(
    viewsets.ReadOnlyModelViewSet
):

    serializer_class = CommitteeInvitationSerializer

    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        return CommitteeMember.objects.filter(
            user=self.request.user
        ).select_related(
            "event",
            "event__organizer"
        ).order_by("-invited_at")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def decision(self, request, pk=None):

        serializer = InvitationDecisionSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        invitation = self.get_object()

        event = Event.objects.select_for_update().get(
            pk=invitation.event_id
        )

        invitation = get_object_or_404(
            CommitteeMember.objects.select_for_update(),
            pk=invitation.pk,
            user=request.user,
            event=event
        )

        if event.status in [
            Event.Status.CANCELLED,
            Event.Status.COMPLETED
        ]:
            raise ValidationError(
                "Cette manifestation n'est plus active."
            )

        if invitation.invitation_status != (
            CommitteeMember.InvitationStatus.PENDING
        ):
            raise ValidationError(
                "Cette invitation a déjà été traitée."
            )

        decision = serializer.validated_data["decision"]

        invitation.invitation_status = decision

        if decision == "ACCEPTED":

            invitation.accepted_at = timezone.now()

            message = (
                "Invitation acceptée. "
                "Vous êtes membre du comité scientifique."
            )

        else:

            invitation.accepted_at = None

            message = "Invitation refusée."

        invitation.save(
            update_fields=[
                "invitation_status",
                "accepted_at"
            ]
        )

        return Response({
            "message": message,
            "invitation": self.get_serializer(
                invitation
            ).data
        })
