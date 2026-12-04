from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from events.models import Event
from submissions.models import Submission

from .models import ScientificSession

from .serializers import (
    ScientificSessionSerializer,
    SessionCreateSerializer,
    AddCommunicationSerializer,
    SessionCommunicationSerializer,
    EligibleSubmissionSerializer,
)

from .services import (
    check_program_permission,
    check_event_status,
    create_session,
    add_communication,
)


class OrganizerProgramEventsView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        queryset = Event.objects.filter(
            status=Event.Status.PUBLISHED
        ).order_by("start_date")

        if not user.is_superuser:
            if not user.groups.filter(
                name__in=["A2", "N1", "N4"]
            ).exists():
                queryset = queryset.none()
            else:
                queryset = queryset.filter(organizer=user)

        return Response([
            {
                "id": event.id,
                "title": event.title,
                "slug": event.slug,
                "start_date": event.start_date,
                "end_date": event.end_date,
                "location": event.location,
                "themes": [
                    {
                        "id": theme.id,
                        "name": theme.name,
                    }
                    for theme in event.themes.all()
                ],
            }
            for event in queryset.prefetch_related("themes")
        ])


class EventSessionsView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        queryset = ScientificSession.objects.filter(
            event=event
        ).select_related(
            "theme",
            "chair",
        ).prefetch_related(
            "guests",
            "communications",
        )

        return Response(
            ScientificSessionSerializer(
                queryset,
                many=True,
            ).data
        )

    def post(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        serializer = SessionCreateSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        session = create_session(
            event_id=event_id,
            actor=request.user,
            validated_data=serializer.validated_data,
        )

        return Response(
            ScientificSessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )


class SessionDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        session = get_object_or_404(
            ScientificSession.objects.select_related("event"),
            pk=session_id,
        )

        check_program_permission(
            request.user,
            session.event,
        )

        return Response(
            ScientificSessionSerializer(session).data
        )


class EligibleSubmissionsView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        check_event_status(event)

        queryset = Submission.objects.filter(
            event=event,
            decision=Submission.Decision.ACCEPTED,
            accepted_format__in=["ORAL", "POSTER"],
            is_withdrawn=False,
            program_placement__isnull=True,
        ).select_related(
            "theme"
        ).prefetch_related(
            "authors"
        ).order_by("title")

        return Response(
            EligibleSubmissionSerializer(
                queryset,
                many=True,
            ).data
        )


class SessionCommunicationsView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = get_object_or_404(
            ScientificSession.objects.select_related("event"),
            pk=session_id,
        )

        check_program_permission(
            request.user,
            session.event,
        )

        serializer = AddCommunicationSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        placement = add_communication(
            session_id=session_id,
            actor=request.user,
            **serializer.validated_data,
        )

        return Response(
            SessionCommunicationSerializer(placement).data,
            status=status.HTTP_201_CREATED,
        )

from .models import ScientificGuest
from .serializers import (
    ScientificGuestCreateSerializer,
    OrganizerGuestSerializer,
)
from .services import create_scientific_guest


class EventGuestsView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        guests = ScientificGuest.objects.filter(
            event=event
        ).select_related(
            "session",
            "registration",
        ).order_by("full_name")

        return Response(
            OrganizerGuestSerializer(
                guests,
                many=True,
            ).data
        )

    def post(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        serializer = ScientificGuestCreateSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        guest = create_scientific_guest(
            event_id=event_id,
            actor=request.user,
            validated_data=serializer.validated_data,
        )

        return Response(
            OrganizerGuestSerializer(guest).data,
            status=status.HTTP_201_CREATED,
        )

from rest_framework.permissions import AllowAny

from .models import ProgramSettings

from .serializers import (
    SessionUpdateSerializer,
    AuthorDeadlineSerializer,
    ProgramSettingsSerializer,
    PublicSessionSerializer,
)

from .services import (
    update_session,
    publish_program,
    update_author_deadline,
)

from .withdrawal_service import get_author_deadline


class SessionUpdateView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request, session_id):
        session = get_object_or_404(
            ScientificSession.objects.select_related("event"),
            pk=session_id,
        )

        check_program_permission(
            request.user,
            session.event,
        )

        serializer = SessionUpdateSerializer(
            instance=session,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        data = dict(serializer.validated_data)
        reason = data.pop("reason", "")

        session = update_session(
            session_id=session_id,
            actor=request.user,
            validated_data=data,
            reason=reason,
        )

        return Response(
            ScientificSessionSerializer(session).data
        )


class ProgramConfigurationView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        settings = ProgramSettings.objects.filter(
            event=event
        ).first()

        return Response({
            "event": event.id,
            "author_registration_deadline": get_author_deadline(event),
            "is_published": settings.is_published if settings else False,
            "published_at": settings.published_at if settings else None,
        })

    def patch(self, request, event_id):
        event = get_object_or_404(Event, pk=event_id)

        check_program_permission(request.user, event)

        serializer = AuthorDeadlineSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        settings = update_author_deadline(
            event_id=event_id,
            actor=request.user,
            deadline=serializer.validated_data[
                "author_registration_deadline"
            ],
            reason=serializer.validated_data["reason"],
        )

        return Response(
            ProgramSettingsSerializer(settings).data
        )


class PublishProgramView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, event_id):
        settings = publish_program(
            event_id=event_id,
            actor=request.user,
        )

        return Response(
            ProgramSettingsSerializer(settings).data
        )


class PublicProgramView(APIView):

    permission_classes = [AllowAny]

    def get(self, request, slug):
        event = get_object_or_404(
            Event,
            slug=slug,
            status__in=[
                Event.Status.PUBLISHED,
                Event.Status.COMPLETED,
            ],
            program_settings__is_published=True,
        )

        sessions = event.scientific_sessions.select_related(
            "theme",
            "chair",
        ).prefetch_related(
            "guests",
            "communications",
        )

        response = Response({
            "event": {
                "id": event.id,
                "title": event.title,
                "slug": event.slug,
                "start_date": event.start_date,
                "end_date": event.end_date,
                "location": event.location,
            },
            "published_at": event.program_settings.published_at,
            "sessions": PublicSessionSerializer(
                sessions,
                many=True,
            ).data,
        })

        response["Cache-Control"] = "no-cache"

        return response
