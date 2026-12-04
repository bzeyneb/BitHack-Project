from rest_framework import serializers

from events.models import Theme
from submissions.models import Submission

from .models import (
    ScientificSession,
    SessionCommunication,
    ScientificGuest,
    ProgramSettings,
)


class SessionCommunicationSerializer(serializers.ModelSerializer):

    title = serializers.CharField(
        source="submission.title",
        read_only=True,
    )

    accepted_format = serializers.CharField(
        source="submission.accepted_format",
        read_only=True,
    )

    presenter_name = serializers.CharField(
        source="presenter.full_name",
        read_only=True,
    )

    class Meta:
        model = SessionCommunication

        fields = [
            "id",
            "submission",
            "title",
            "accepted_format",
            "presenter",
            "presenter_name",
            "presentation_mode",
            "position",
            "duration_minutes",
        ]


class ScientificGuestSerializer(serializers.ModelSerializer):

    class Meta:
        model = ScientificGuest

        fields = [
            "id",
            "full_name",
            "affiliation",
            "talk_title",
            "biography",
            "is_remote",
        ]


class ScientificSessionSerializer(serializers.ModelSerializer):

    theme_name = serializers.CharField(
        source="theme.name",
        read_only=True,
        default="",
    )

    communications = serializers.SerializerMethodField()

    guests = ScientificGuestSerializer(
        many=True,
        read_only=True,
    )

    duration_minutes = serializers.SerializerMethodField()

    used_minutes = serializers.SerializerMethodField()

    class Meta:
        model = ScientificSession

        fields = [
            "id",
            "event",
            "theme",
            "theme_name",
            "title",
            "session_type",
            "mode",
            "start_at",
            "end_at",
            "room",
            "meeting_url",
            "chair",
            "chair_name",
            "description",
            "is_completed",
            "duration_minutes",
            "used_minutes",
            "communications",
            "guests",
        ]

    def get_communications(self, obj):
        queryset = obj.communications.filter(
            submission__is_withdrawn=False
        ).select_related(
            "submission",
            "presenter",
        )

        return SessionCommunicationSerializer(
            queryset,
            many=True,
        ).data

    def get_duration_minutes(self, obj):
        return int(
            (obj.end_at - obj.start_at).total_seconds() / 60
        )

    def get_used_minutes(self, obj):
        return sum(
            obj.communications.filter(
                submission__is_withdrawn=False
            ).values_list(
                "duration_minutes",
                flat=True,
            )
        )


class SessionCreateSerializer(serializers.ModelSerializer):

    theme = serializers.PrimaryKeyRelatedField(
        queryset=Theme.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = ScientificSession

        fields = [
            "theme",
            "title",
            "session_type",
            "mode",
            "start_at",
            "end_at",
            "room",
            "meeting_url",
            "chair",
            "chair_name",
            "description",
        ]

        validators = []


class AddCommunicationSerializer(serializers.Serializer):

    submission_id = serializers.IntegerField(min_value=1)

    presenter_id = serializers.IntegerField(min_value=1)

    position = serializers.IntegerField(
        min_value=1,
        default=1,
    )

    duration_minutes = serializers.IntegerField(
        min_value=1,
        max_value=480,
        default=15,
    )

    presentation_mode = serializers.ChoiceField(
        choices=SessionCommunication.PresentationMode.choices,
        default="ONSITE",
    )


class EligibleSubmissionSerializer(serializers.ModelSerializer):

    authors = serializers.SerializerMethodField()

    theme_name = serializers.CharField(
        source="theme.name",
        read_only=True,
    )

    class Meta:
        model = Submission

        fields = [
            "id",
            "reference",
            "title",
            "theme",
            "theme_name",
            "language",
            "accepted_format",
            "authors",
        ]

    def get_authors(self, obj):
        return [
            {
                "id": author.id,
                "full_name": author.full_name,
                "author_order": author.author_order,
            }
            for author in obj.authors.all()
        ]


class ProgramSettingsSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProgramSettings

        fields = [
            "event",
            "author_registration_deadline",
            "is_published",
            "published_at",
            "updated_at",
        ]

        read_only_fields = [
            "event",
            "is_published",
            "published_at",
            "updated_at",
        ]

class ScientificGuestCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = ScientificGuest

        fields = [
            "session",
            "full_name",
            "email",
            "affiliation",
            "talk_title",
            "biography",
            "is_remote",
        ]

        validators = []

    def validate_email(self, value):
        return value.strip().lower()


class OrganizerGuestSerializer(serializers.ModelSerializer):

    session_title = serializers.CharField(
        source="session.title",
        read_only=True,
        default="",
    )

    registration_reference = serializers.UUIDField(
        source="registration.reference",
        read_only=True,
        allow_null=True,
    )

    registration_amount = serializers.DecimalField(
        source="registration.amount",
        max_digits=12,
        decimal_places=2,
        read_only=True,
        allow_null=True,
    )

    payment_status = serializers.CharField(
        source="registration.payment_status",
        read_only=True,
        default="",
    )

    class Meta:
        model = ScientificGuest

        fields = [
            "id",
            "event",
            "session",
            "session_title",
            "full_name",
            "email",
            "affiliation",
            "talk_title",
            "biography",
            "is_remote",
            "registration_reference",
            "registration_amount",
            "payment_status",
            "created_at",
        ]

class SessionUpdateSerializer(SessionCreateSerializer):

    reason = serializers.CharField(
        max_length=2000,
        allow_blank=False,
    )

    class Meta(SessionCreateSerializer.Meta):
        fields = SessionCreateSerializer.Meta.fields + [
            "reason",
        ]


class AuthorDeadlineSerializer(serializers.Serializer):

    author_registration_deadline = serializers.DateTimeField()

    reason = serializers.CharField(
        max_length=2000,
        allow_blank=False,
    )


class PublicSessionSerializer(ScientificSessionSerializer):

    class Meta(ScientificSessionSerializer.Meta):

        fields = [
            "id",
            "theme_name",
            "title",
            "session_type",
            "mode",
            "start_at",
            "end_at",
            "room",
            "chair_name",
            "description",
            "communications",
            "guests",
        ]

    def get_communications(self, obj):
        placements = obj.communications.filter(
            submission__is_withdrawn=False,
            submission__decision="ACCEPTED",
        ).select_related(
            "submission",
            "presenter",
        ).prefetch_related(
            "submission__authors__institution"
        )

        return [
            {
                "title": item.submission.title,
                "accepted_format": item.submission.accepted_format,
                "presenter_name": item.presenter.full_name,
                "presentation_mode": item.presentation_mode,
                "position": item.position,
                "duration_minutes": item.duration_minutes,
                "authors": [
                    {
                        "full_name": author.full_name,
                        "affiliation": author.institution.name,
                    }
                    for author in item.submission.authors.all()
                ],
            }
            for item in placements
        ]
