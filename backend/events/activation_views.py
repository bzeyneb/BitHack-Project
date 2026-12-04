
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.decorators import (
    api_view,
    permission_classes,
    throttle_classes
)
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from accounts.models import Institution, UserProfile

from .models import (
    Event,
    CommitteeMember,
    ExternalInvitation
)

from .external_invitation_serializers import (
    ExternalActivationSerializer
)


User = get_user_model()


class ActivationThrottle(AnonRateThrottle):
    rate = "20/hour"


def check_invitation(invitation):

    if invitation.status != ExternalInvitation.Status.PENDING:
        raise ValidationError(
            "Cette invitation a déjà été traitée."
        )

    if invitation.expires_at <= timezone.now():
        raise ValidationError(
            "Cette invitation a expiré."
        )

    if invitation.event.status in [
        Event.Status.COMPLETED,
        Event.Status.CANCELLED
    ]:
        raise ValidationError(
            "Cette manifestation n'est plus active."
        )


# ==========================================
# CONSULTER UNE INVITATION
# ==========================================

@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([ActivationThrottle])
def invitation_details(request, token):

    invitation = get_object_or_404(
        ExternalInvitation.objects.select_related("event"),
        token=token
    )

    check_invitation(invitation)

    return Response({
        "first_name": invitation.first_name,
        "last_name": invitation.last_name,
        "email": invitation.email,
        "institution": invitation.institution_name,
        "country": invitation.country,
        "event_title": invitation.event.title,
        "role": invitation.role,
        "expertise": invitation.expertise,
        "expires_at": invitation.expires_at,
    })


# ==========================================
# ACTIVER UN NOUVEAU COMPTE
# ==========================================

@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ActivationThrottle])
def activate_external_account(request):

    serializer = ExternalActivationSerializer(
        data=request.data
    )

    serializer.is_valid(raise_exception=True)

    token = serializer.validated_data["token"]
    password = serializer.validated_data["password"]

    try:

        with transaction.atomic():

            invitation = get_object_or_404(
                ExternalInvitation,
                token=token
            )

            event = Event.objects.select_for_update().get(
                pk=invitation.event_id
            )

            invitation = get_object_or_404(
                ExternalInvitation.objects.select_for_update(),
                pk=invitation.pk
            )

            check_invitation(invitation)

            # Ne jamais remplacer le mot de passe
            # d'un compte déjà existant.

            if User.objects.filter(
                email__iexact=invitation.email
            ).exists():

                raise ValidationError(
                    "Un compte utilise déjà cette adresse. "
                    "Contactez l'organisateur pour recevoir "
                    "une invitation sur votre compte existant."
                )

            # Vérifier l'unicité du président.

            if invitation.role == CommitteeMember.Role.PRESIDENT:

                if CommitteeMember.objects.filter(
                    event=event,
                    role=CommitteeMember.Role.PRESIDENT
                ).exists():

                    raise ValidationError(
                        "Un président est déjà désigné."
                    )

            # Récupérer ou créer l'institution externe.

            institution = Institution.objects.filter(
                name__iexact=invitation.institution_name,
                country__iexact=invitation.country,
                type="EXTERNAL"
            ).first()

            if institution is None:

                institution = Institution.objects.create(
                    name=invitation.institution_name,
                    country=invitation.country,
                    type="EXTERNAL"
                )

            # Générer un identifiant unique.

            username = f"expert_{uuid.uuid4().hex}"

            user = User(
                username=username,
                email=invitation.email,
                first_name=invitation.first_name,
                last_name=invitation.last_name,
                is_active=True
            )

            try:
                validate_password(password, user=user)

            except DjangoValidationError as exc:
                raise ValidationError({
                    "password": exc.messages
                })

            user.set_password(password)
            user.save()

            # Créer le profil scientifique.

            UserProfile.objects.update_or_create(
                user=user,
                defaults={
                    "institution": institution,
                    "is_external": True
                }
            )

            # Ajouter le chercheur au comité.

            member = CommitteeMember.objects.create(
                event=event,
                user=user,
                affiliation=institution,
                role=invitation.role,
                expertise=invitation.expertise,
                invitation_status=(
                    CommitteeMember.InvitationStatus.ACCEPTED
                ),
                accepted_at=timezone.now()
            )

            # Consommer définitivement l'invitation.

            invitation.status = (
                ExternalInvitation.Status.ACCEPTED
            )

            invitation.user = user
            invitation.responded_at = timezone.now()

            invitation.save(
                update_fields=[
                    "status",
                    "user",
                    "responded_at"
                ]
            )

    except IntegrityError:

        raise ValidationError(
            "Impossible d'activer ce compte. "
            "Vérifiez que l'invitation est toujours valide."
        )

    return Response({
        "message": (
            "Compte activé avec succès. "
            "Votre participation est confirmée."
        ),
        "username": user.username,
        "full_name": user.get_full_name(),
        "event_title": event.title,
        "committee_member_id": member.id,
    }, status=201)
