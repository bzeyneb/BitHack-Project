from rest_framework import serializers
from django.utils import timezone
from zoneinfo import ZoneInfo
from .models import Event, CommitteeMember, Theme


class PublicThemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Theme
        fields = ('id', 'name', 'description')


class PublicCommitteeSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    affiliation = serializers.CharField(source='affiliation.name')
    role_label = serializers.CharField(source='get_role_display')

    def get_name(self, obj):
        return obj.user.get_full_name().strip() or 'Membre du comité'

    class Meta:
        model = CommitteeMember
        fields = ('name', 'affiliation', 'role', 'role_label', 'expertise')


class PublicEventSerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source='institution.name')
    event_type_label = serializers.CharField(source='get_event_type_display')
    scope_label = serializers.CharField(source='get_scope_display', read_only=True)
    format_label = serializers.CharField(source='get_format_display', read_only=True)
    organizer_name = serializers.SerializerMethodField()
    themes = PublicThemeSerializer(many=True)
    committee = PublicCommitteeSerializer(source='public_committee', many=True)
    submission_open = serializers.SerializerMethodField()
    submission_status = serializers.SerializerMethodField()
    event_status = serializers.SerializerMethodField()
    duration_days = serializers.SerializerMethodField()
    statistics = serializers.SerializerMethodField()

    def get_organizer_name(self, obj):
        return obj.organizer.get_full_name().strip() or obj.institution.name

    def get_submission_open(self, obj):
        return self.get_submission_status(obj) == 'OPEN'

    def get_submission_status(self, obj):
        now = timezone.now()
        if not obj.submission_start or not obj.submission_deadline:
            return 'NOT_CONFIGURED'
        if now < obj.submission_start:
            return 'UPCOMING'
        if now > obj.submission_deadline:
            return 'CLOSED'
        return 'OPEN'

    def get_event_status(self, obj):
        now = timezone.now()
        if not obj.start_date or not obj.end_date:
            return 'TO_BE_ANNOUNCED'
        if now < obj.start_date:
            return 'UPCOMING'
        if now > obj.end_date:
            return 'FINISHED'
        return 'ONGOING'

    def get_duration_days(self, obj):
        if not obj.start_date or not obj.end_date:
            return None
        tz = ZoneInfo('Africa/Algiers')
        start = timezone.localtime(obj.start_date, tz).date()
        end = timezone.localtime(obj.end_date, tz).date()
        return max(1, (end - start).days + 1)

    def get_statistics(self, obj):
        members = obj.public_committee
        return {
            'themes_count': len(obj.themes.all()),
            'committee_count': len(members),
            'reviewers_count': sum(m.role == CommitteeMember.Role.REVIEWER for m in members),
            'external_members_count': sum(bool(getattr(getattr(m.user, 'profile', None), 'is_external', False)) for m in members),
            'institutions_count': len({m.affiliation_id for m in members}),
            'president_confirmed': any(m.role == CommitteeMember.Role.PRESIDENT for m in members),
        }

    class Meta:
        model = Event
        fields = (
            'id', 'slug', 'title', 'event_type', 'event_type_label',
            'scope', 'scope_label', 'format', 'format_label',
            'institution_name', 'organizer_name', 'description', 'objectives',
            'location', 'start_date', 'end_date', 'submission_start',
            'submission_deadline', 'review_deadline', 'notification_date',
            'submission_instructions', 'published_at', 'themes', 'committee',
            'submission_open', 'submission_status', 'event_status',
            'duration_days', 'statistics',
        )
