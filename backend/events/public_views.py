from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.permissions import AllowAny
from .models import Event, CommitteeMember
from .public_serializers import PublicEventSerializer

class PublicEventViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PublicEventSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Event.objects.filter(
            status=Event.Status.PUBLISHED,
            published_at__lte=timezone.now(),
        ).select_related("organizer", "institution").prefetch_related(
            "themes",
            Prefetch("committee_members", queryset=CommitteeMember.objects.filter(
                invitation_status=CommitteeMember.InvitationStatus.ACCEPTED
            ).select_related("user", "affiliation"), to_attr="public_committee"),
        )
