
from rest_framework import serializers

from .models import ExternalInvitation


class ExternalInvitationSerializer(serializers.ModelSerializer):

    event_title = serializers.CharField(
        source="event.title",
        read_only=True
    )

    class Meta:
        model = ExternalInvitation

        fields = [
            "id",
            "event",
            "event_title",
            "first_name",
            "last_name",
            "email",
            "institution_name",
            "country",
            "expertise",
            "role",
            "status",
            "created_at",
            "expires_at",
            "responded_at",
        ]

        read_only_fields = [
            "id",
            "event",
            "status",
            "created_at",
            "expires_at",
            "responded_at",
        ]

    def validate_email(self, value):
        return value.strip().lower()
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError


class ExternalActivationSerializer(serializers.Serializer):

    token = serializers.UUIDField()

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        max_length=128,
        trim_whitespace=False
    )

    confirm_password = serializers.CharField(
        write_only=True,
        max_length=128,
        trim_whitespace=False
    )

    def validate(self, attrs):

        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "Les mots de passe ne correspondent pas."
            })

        try:
            validate_password(attrs["password"])

        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                "password": exc.messages
            })

        return attrs