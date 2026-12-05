
from django.conf import settings
from core import emails
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Event, CommitteeMember, ExternalInvitation
from .permissions import IsEventOrganizer
from .external_invitation_serializers import (
    ExternalInvitationSerializer
)


class ExternalInvitationViewSet(viewsets.ModelViewSet):

    serializer_class = ExternalInvitationSerializer

    permission_classes = [IsEventOrganizer]

    http_method_names = [
        "get", "post", "head", "options"
    ]

    def get_event(self):

        return get_object_or_404(
            Event,
            pk=self.kwargs["event_id"],
            organizer=self.request.user
        )

    def get_queryset(self):

        return ExternalInvitation.objects.filter(
            event=self.get_event()
        )

    def check_object_permissions(self, request, obj):

        if obj.event.organizer_id != request.user.id:
            self.permission_denied(request)

    def create(self, request, *args, **kwargs):

        serializer = self.get_serializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:

            with transaction.atomic():

                event = Event.objects.select_for_update().get(
                    pk=self.get_event().pk
                )

                if event.status in [
                    Event.Status.CANCELLED,
                    Event.Status.COMPLETED
                ]:
                    raise ValidationError(
                        "Cette manifestation n'est plus active."
                    )

                email = serializer.validated_data["email"]

                role = serializer.validated_data.get(
                    "role",
                    CommitteeMember.Role.REVIEWER
                )

                ExternalInvitation.objects.filter(
                    event=event,
                    status="PENDING",
                    expires_at__lte=timezone.now()
                ).update(status="EXPIRED")

                if CommitteeMember.objects.filter(
                    event=event,
                    user__email__iexact=email
                ).exists():

                    raise ValidationError(
                        "Ce chercheur appartient déjà au comité."
                    )

                if ExternalInvitation.objects.filter(
                    event=event,
                    email__iexact=email,
                    status="PENDING"
                ).exists():

                    raise ValidationError(
                        "Une invitation est déjà en attente."
                    )

                if role == CommitteeMember.Role.PRESIDENT:

                    president_exists = CommitteeMember.objects.filter(
                        event=event,
                        role="PRESIDENT"
                    ).exists()

                    president_invited = ExternalInvitation.objects.filter(
                        event=event,
                        role="PRESIDENT",
                        status="PENDING"
                    ).exists()

                    if president_exists or president_invited:

                        raise ValidationError(
                            "Un président est déjà désigné ou invité."
                        )

                invitation = serializer.save(
                    event=event,
                    invited_by=request.user
                )

        except IntegrityError:

            raise ValidationError(
                "Impossible de créer cette invitation."
            )

        frontend_url = settings.FRONTEND_URL.rstrip("/")

        invitation_url = (
            f"{frontend_url}/?invitation={invitation.token}"
        )

        subject = (
            f"Invitation scientifique — {event.title}"
        )

        try:

            sent = emails.build(
                invitation.email,
                subject,
                (
                    "Vous êtes invité à rejoindre le comité scientifique "
                    f"de la manifestation « {event.title} »."
                ),
                template="invitation_externe",
                event=event,
                name=f"{invitation.first_name} {invitation.last_name}",
                details=[
                    ("Rôle proposé", invitation.get_role_display()),
                    ("Institution", invitation.institution_name),
                    ("Validité du lien", "7 jours"),
                ],
                action_url=invitation_url,
            ).send(fail_silently=False)

            email_sent = sent == 1

        except Exception:

            email_sent = False

        return Response({
            "message": (
                "Invitation enregistrée."
                if email_sent
                else "Invitation enregistrée, mais échec de l'envoi."
            ),
            "email_sent": email_sent,
            "invitation": self.get_serializer(invitation).data
        }, status=status.HTTP_201_CREATED)
