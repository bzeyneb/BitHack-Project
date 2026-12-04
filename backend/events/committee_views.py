
from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Event, CommitteeMember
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
    # RÉCUPÉRER LA MANIFESTATION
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
    # VÉRIFIER LE STATUT DE LA MANIFESTATION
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
    # AJOUTER UN MEMBRE
    # ==========================================

    def perform_create(self, serializer):

        try:

            with transaction.atomic():

                event = Event.objects.select_for_update().get(
                    pk=self.get_event().pk
                )

                self.check_event_status(event)

                user = serializer.validated_data["user"]

                if user.is_superuser or not (
                    user.groups.filter(
                        name__in=["A2", "N4"]
                    ).exists()
                    or user.profile.is_external
                ):
                    raise ValidationError({
                        "user": "Ce compte ne peut pas "
                                "intégrer le comité scientifique."
                    })

                serializer.save(
                    event=event,
                    affiliation=user.profile.institution,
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

                event = Event.objects.select_for_update().get(
                    pk=self.get_event().pk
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

                serializer.instance = member

                serializer.save()

        except IntegrityError:

            raise ValidationError(
                "Impossible de modifier le rôle de ce membre. "
                "Vérifiez qu'un président n'existe pas déjà."
            )

    # ==========================================
    # SUPPRIMER UN MEMBRE
    # ==========================================

    @transaction.atomic
    def perform_destroy(self, instance):

        event = Event.objects.select_for_update().get(
            pk=self.get_event().pk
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
                Q(
                    profile__institution__name__icontains=search
                )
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

                "institution": (
                    user.profile.institution.name
                ),

                "is_external": user.profile.is_external,
            })

        return Response(results)
