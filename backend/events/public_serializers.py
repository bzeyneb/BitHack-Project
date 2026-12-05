from rest_framework import serializers
from django.utils import timezone
from .models import Event, CommitteeMember, Theme

class PublicThemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Theme
        fields = ("id", "name", "description")

class PublicCommitteeSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    affiliation = serializers.CharField(source="affiliation.name")
    role_label = serializers.CharField(source="get_role_display")

    def get_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    class Meta:
        model = CommitteeMember
        fields = ("name", "affiliation", "role", "role_label", "expertise")

class PublicEventSerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source="institution.name")
    event_type_label = serializers.CharField(source="get_event_type_display")
    organizer_name = serializers.SerializerMethodField()
    themes = PublicThemeSerializer(many=True)
    committee = PublicCommitteeSerializer(source="public_committee", many=True)
    submission_open = serializers.SerializerMethodField()

    organisation = serializers.SerializerMethodField()

    def get_organisation(self, obj):
        return [
            {
                "name": m.user.get_full_name() or m.user.username,
                "affiliation": getattr(getattr(getattr(m.user, "profile", None), "institution", None), "name", ""),
                "role_label": m.get_role_display(),
            }
            for m in obj.organisation_members.select_related("user__profile__institution")
        ]

    def get_organizer_name(self, obj):
        return obj.organizer.get_full_name() or obj.organizer.username

    def get_submission_open(self, obj):
        now = timezone.now()
        return bool(obj.submission_start and obj.submission_deadline and obj.submission_start <= now <= obj.submission_deadline)

    class Meta:
        model = Event
        fields = ("id", "slug", "title", "event_type", "event_type_label", "institution_name", "organizer_name", "description", "objectives", "location", "start_date", "end_date", "submission_start", "submission_deadline", "review_deadline", "notification_date", "submission_instructions", "published_at", "themes", "committee", "organisation", "format", "submission_open")
