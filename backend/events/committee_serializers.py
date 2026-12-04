
from rest_framework import serializers

from .models import CommitteeMember


class CommitteeMemberSerializer(serializers.ModelSerializer):

    full_name = serializers.SerializerMethodField()

    email = serializers.EmailField(
        source="user.email",
        read_only=True
    )

    affiliation_name = serializers.CharField(
        source="affiliation.name",
        read_only=True
    )

    role_label = serializers.CharField(
        source="get_role_display",
        read_only=True
    )

    invitation_status_label = serializers.CharField(
        source="get_invitation_status_display",
        read_only=True
    )

    is_external = serializers.SerializerMethodField()

    class Meta:

        model = CommitteeMember

        fields = [
            "id",
            "event",
            "user",
            "full_name",
            "email",
            "affiliation",
            "affiliation_name",
            "role",
            "role_label",
            "expertise",
            "is_external",
            "invitation_status",
            "invitation_status_label",
            "invited_at",
            "accepted_at",
        ]

        read_only_fields = [
            "id",
            "event",
            "affiliation",
            "invitation_status",
            "invited_at",
            "accepted_at",
        ]

        validators = []

    def get_full_name(self, obj):

        return (
            obj.user.get_full_name()
            or obj.user.username
        )

    def get_is_external(self, obj):

        profile = getattr(obj.user, "profile", None)

        return bool(
            profile and profile.is_external
        )

    def validate_expertise(self, value):

        return value.strip()

    def validate(self, attrs):

        event = self.context["event"]

        user = attrs.get(
            "user",
            getattr(self.instance, "user", None)
        )

        role = attrs.get(
            "role",
            getattr(
                self.instance,
                "role",
                CommitteeMember.Role.REVIEWER
            )
        )

        profile = getattr(user, "profile", None)

        if not user or not user.is_active:
            raise serializers.ValidationError({
                "user": "Utilisateur invalide ou inactif."
            })

        if not profile or not profile.institution:
            raise serializers.ValidationError({
                "user": "Ce chercheur doit appartenir à une institution."
            })

        if self.instance and user.id != self.instance.user_id:
            raise serializers.ValidationError({
                "user": "Impossible de remplacer le membre."
            })

        members = CommitteeMember.objects.filter(
            event=event
        )

        if self.instance:
            members = members.exclude(
                pk=self.instance.pk
            )

        if members.filter(user=user).exists():

            raise serializers.ValidationError({
                "user": "Ce chercheur appartient déjà au comité."
            })

        if role == CommitteeMember.Role.PRESIDENT:

            if members.filter(
                role=CommitteeMember.Role.PRESIDENT
            ).exists():

                raise serializers.ValidationError({
                    "role": "Un président existe déjà pour cette manifestation."
                })

        return attrs
class CommitteeInvitationSerializer(serializers.ModelSerializer):

    event_title = serializers.CharField(
        source="event.title",
        read_only=True
    )

    event_location = serializers.CharField(
        source="event.location",
        read_only=True
    )

    start_date = serializers.DateTimeField(
        source="event.start_date",
        read_only=True
    )

    end_date = serializers.DateTimeField(
        source="event.end_date",
        read_only=True
    )

    organizer_name = serializers.SerializerMethodField()

    class Meta:
        model = CommitteeMember

        fields = [
            "id",
            "event",
            "event_title",
            "event_location",
            "start_date",
            "end_date",
            "organizer_name",
            "role",
            "expertise",
            "invitation_status",
            "invited_at",
            "accepted_at",
        ]

        read_only_fields = fields

    def get_organizer_name(self, obj):

        organizer = obj.event.organizer

        return (
            organizer.get_full_name()
            or organizer.username
        )


class InvitationDecisionSerializer(serializers.Serializer):

    decision = serializers.ChoiceField(
        choices=["ACCEPTED", "DECLINED"]
    )