
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Event, CommitteeMember, ExternalInvitation
from .permissions import IsCommitteeOrganizer
from .committee_serializers import CommitteeMemberSerializer


User = get_user_model()


class CommitteeMemberViewSet(viewsets.ModelViewSet):

    serializer_class = CommitteeMemberSerializer

    permission_classes = [IsCommitteeOrganizer]

    http_method_names = [
        "get",
        "post",
        "patch",
        "delete",
        "head",
        "options",
    ]

    # ==========================================
    # RECUPERER LA MANIFESTATION
    # ==========================================

    def get_event(self):

        return get_object_or_404(
            Event,
            id=self.kwargs["event_id"],
            organizer=self.request.user
        )

    # ==========================================
    # LISTE DES MEMBRES
    # ==========================================

    def get_queryset(self):

        return CommitteeMember.objects.filter(
            event=self.get_event()
        ).select_related(
            "user",
            "user__profile",
            "affiliation"
        ).order_by("role", "user__username")

    def get_serializer_context(self):

        context = super().get_serializer_context()

        context["event"] = self.get_event()

        return context

    # ==========================================
    # VERIFIER LE STATUT
    # ==========================================

    def check_event_status(self, event):

        if event.status in [
            Event.Status.COMPLETED,
            Event.Status.CANCELLED
        ]:

            raise ValidationError(
                "Le comité de cette manifestation "
                "ne peut plus être modifié."
            )

    # ==========================================
    # VERIFIER LA DISPONIBILITE DU PRESIDENT
    # ==========================================

    def check_president_availability(
        self, event, role, member_id=None
    ):

        if role != CommitteeMember.Role.PRESIDENT:
            return

        presidents = CommitteeMember.objects.filter(
            event=event,
            role=CommitteeMember.Role.PRESIDENT
        )

        if member_id is not None:
            presidents = presidents.exclude(pk=member_id)

        if presidents.exists():

            raise ValidationError({
                "role": "Un président est déjà désigné."
            })

        pending_invitation = ExternalInvitation.objects.filter(
            event=event,
            role=CommitteeMember.Role.PRESIDENT,
            status=ExternalInvitation.Status.PENDING,
            expires_at__gt=timezone.now()
        ).exists()

        if pending_invitation:

            raise ValidationError({
                "role": (
                    "Le rôle de président est réservé "
                    "à un expert externe invité."
                )
            })

    # ==========================================
    # AJOUTER UN MEMBRE
    # ==========================================

    def perform_create(self, serializer):

        try:

            with transaction.atomic():

                event = get_object_or_404(
                    Event.objects.select_for_update(),
                    pk=self.kwargs["event_id"],
                    organizer=self.request.user
                )

                self.check_event_status(event)

                user = serializer.validated_data["user"]

                profile = getattr(user, "profile", None)

                if (
                    not user.is_active
                    or user.is_superuser
                    or not profile
                    or not profile.institution_id
                ):

                    raise ValidationError({
                        "user": "Ce compte n'est pas éligible."
                    })

                if not (
                    user.groups.filter(
                        name__in=["A2", "N4"]
                    ).exists()
                    or profile.is_external
                ):

                    raise ValidationError({
                        "user": (
                            "Ce compte ne peut pas intégrer "
                            "le comité scientifique."
                        )
                    })

                if CommitteeMember.objects.filter(
                    event=event,
                    user=user
                ).exists():

                    raise ValidationError({
                        "user": "Ce chercheur est déjà membre."
                    })

                if user.email and ExternalInvitation.objects.filter(
                    event=event,
                    email__iexact=user.email,
                    status=ExternalInvitation.Status.PENDING,
                    expires_at__gt=timezone.now()
                ).exists():

                    raise ValidationError({
                        "user": (
                            "Une invitation externe est déjà "
                            "en attente pour ce chercheur."
                        )
                    })

                role = serializer.validated_data.get(
                    "role",
                    CommitteeMember.Role.REVIEWER
                )

                self.check_president_availability(
                    event,
                    role
                )

                serializer.save(
                    event=event,
                    affiliation=profile.institution,
                    invitation_status=(
                        CommitteeMember.InvitationStatus.PENDING
                    )
                )

        except IntegrityError:

            raise ValidationError(
                "Ce membre existe déjà ou "
                "un président est déjà désigné."
            )

    # ==========================================
    # MODIFIER UN MEMBRE
    # ==========================================

    def perform_update(self, serializer):

        try:

            with transaction.atomic():

                event = get_object_or_404(
                    Event.objects.select_for_update(),
                    pk=self.kwargs["event_id"],
                    organizer=self.request.user
                )

                self.check_event_status(event)

                member = get_object_or_404(
                    CommitteeMember.objects.select_for_update(),
                    pk=serializer.instance.pk,
                    event=event
                )

                if member.invitation_status == (
                    CommitteeMember.InvitationStatus.ACCEPTED
                ):

                    raise ValidationError(
                        "Un membre actif ne peut pas être modifié."
                    )

                requested_user = serializer.validated_data.get(
                    "user", member.user
                )

                if requested_user.pk != member.user_id:

                    raise ValidationError({
                        "user": (
                            "Le chercheur associé à ce membre "
                            "ne peut pas être remplacé."
                        )
                    })

                role = serializer.validated_data.get(
                    "role",
                    member.role
                )

                self.check_president_availability(
                    event,
                    role,
                    member_id=member.pk
                )

                serializer.instance = member

                serializer.save()

        except IntegrityError:

            raise ValidationError(
                "Impossible de modifier le rôle de ce membre."
            )

    # ==========================================
    # SUPPRIMER UN MEMBRE
    # ==========================================

    @transaction.atomic
    def perform_destroy(self, instance):

        event = get_object_or_404(
            Event.objects.select_for_update(),
            pk=self.kwargs["event_id"],
            organizer=self.request.user
        )

        self.check_event_status(event)

        member = get_object_or_404(
            CommitteeMember.objects.select_for_update(),
            pk=instance.pk,
            event=event
        )

        if member.invitation_status == (
            CommitteeMember.InvitationStatus.ACCEPTED
        ):

            raise ValidationError(
                "Un membre ayant accepté son invitation "
                "ne peut pas être supprimé."
            )

        member.delete()

    # ==========================================
    # RECHERCHER LES CHERCHEURS DISPONIBLES
    # ==========================================

    @action(
        detail=False,
        methods=["get"],
        url_path="candidates"
    )
    def candidates(self, request, event_id=None):

        event = self.get_event()

        search = request.query_params.get(
            "search", ""
        ).strip()

        existing_members = CommitteeMember.objects.filter(
            event=event
        ).values_list("user_id", flat=True)

        users = User.objects.filter(
            is_active=True,
            is_superuser=False,
            profile__institution__isnull=False
        ).filter(
            Q(groups__name="A2") |
            Q(groups__name="N4") |
            Q(profile__is_external=True)
        ).exclude(
            id__in=existing_members
        ).select_related(
            "profile__institution"
        ).distinct()

        if search:

            users = users.filter(
                Q(username__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(profile__institution__name__icontains=search)
            )

        results = []

        for user in users.order_by("username")[:100]:

            results.append({
                "id": user.id,
                "username": user.username,
                "full_name": (
                    user.get_full_name()
                    or user.username
                ),
                "email": user.email,
                "institution": user.profile.institution.name,
                "is_external": user.profile.is_external,
            })

        return Response(results)
