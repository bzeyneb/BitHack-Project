
from decimal import Decimal

from rest_framework import serializers

from . import workflow
from .models import Event, Room, Validation
from .rooms import occupied, rooms_for


# ==========================================
# M1 : HISTORIQUE DES VALIDATIONS
# ==========================================

def document_row(document):
    from .documents import row

    return row(document)


class M1ValidationSerializer(serializers.ModelSerializer):

    validator_name = serializers.CharField(source="validator.username", read_only=True)

    class Meta:
        model = Validation

        fields = [
            "id",
            "level",
            "decision",
            "comment",
            "allocated_resources",
            "validator_name",
            "allocated_budget",
            "budget_code",
            "created_at",
        ]

        read_only_fields = fields


class BudgetLineSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=100)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)


# ==========================================
# M1 : MANIFESTATIONS SCIENTIFIQUES
# ==========================================

class M1EventSerializer(serializers.ModelSerializer):

    organizer_name = serializers.SerializerMethodField()

    institution_name = serializers.CharField(
        source="institution.name",
        read_only=True
    )

    event_type_label = serializers.CharField(
        source="get_event_type_display",
        read_only=True
    )

    status_label = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    validations = M1ValidationSerializer(
        many=True,
        read_only=True
    )

    warnings = serializers.SerializerMethodField()

    circuit = serializers.SerializerMethodField()

    needs_budget_code = serializers.SerializerMethodField()

    def get_warnings(self, obj):
        return workflow.all_warnings(obj)

    room = serializers.PrimaryKeyRelatedField(
        queryset=Room.objects.all(), required=False, allow_null=True
    )

    room_name = serializers.CharField(
        source="room.name", read_only=True, default=""
    )

    entity = serializers.IntegerField(required=False, write_only=True)

    format_label = serializers.CharField(
        source="get_format_display", read_only=True
    )

    def validate_budget_lines(self, value):
        if not isinstance(value, list) or len(value) > 20:
            raise serializers.ValidationError("Liste de postes invalide.")
        lines = []
        for item in value:
            serializer = BudgetLineSerializer(data=item)
            serializer.is_valid(raise_exception=True)
            lines.append({
                "label": serializer.validated_data["label"],
                "amount": str(serializer.validated_data["amount"]),
            })
        return lines

    documents = serializers.SerializerMethodField()

    def get_documents(self, obj):
        return [document_row(d) for d in obj.documents.all()]

    def get_circuit(self, obj):
        return workflow.circuit(obj)

    def get_needs_budget_code(self, obj):
        return (
            obj.status == Event.Status.PENDING_N2
            and workflow.next_level(obj, "N2") is None
        )

    class Meta:

        model = Event

        fields = [
            "documents",
            "warnings",
            "format",
            "format_label",
            "budget_lines",
            "entity",
            "room",
            "room_name",
            "circuit",
            "needs_budget_code",
            "id",
            "title",
            "slug",
            "event_type",
            "event_type_label",
            "organizer",
            "organizer_name",
            "institution",
            "institution_name",
            "description",
            "objectives",
            "location",
            "start_date",
            "end_date",
            "estimated_budget",
            "approved_budget",
            "budget_code",
            "status",
            "status_label",
            "validations",
            "submitted_at",
            "published_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "slug",
            "organizer",
            "institution",
            "approved_budget",
            "budget_code",
            "status",
            "submitted_at",
            "published_at",
            "created_at",
            "updated_at",
        ]

    # Nom de l'organisateur

    def get_organizer_name(self, obj):

        return (
            obj.organizer.get_full_name()
            or obj.organizer.username
        )

    # Validation du titre

    def validate_title(self, value):

        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Le titre est obligatoire."
            )

        return value

    # Validation du budget

    def validate_estimated_budget(self, value):

        if value < 0:
            raise serializers.ValidationError(
                "Le budget ne peut pas être négatif."
            )

        return value

    # Validation des dates

    def validate(self, attrs):

        # Le budget previsionnel est la somme des postes
        if attrs.get("budget_lines"):
            attrs["estimated_budget"] = sum(
                Decimal(line["amount"]) for line in attrs["budget_lines"]
            )

        start_date = attrs.get(
            "start_date",
            getattr(self.instance, "start_date", None)
        )

        end_date = attrs.get(
            "end_date",
            getattr(self.instance, "end_date", None)
        )

        room = attrs.get("room", getattr(self.instance, "room", None))

        if room and start_date and end_date and end_date >= start_date:
            request = self.context.get("request")
            entity = getattr(self.instance, "institution", None)
            if entity is None and request:
                chain = workflow.allowed_entities(request.user)
                entity = next(
                    (e for e in chain if e.id == attrs.get("entity")),
                    chain[0] if chain else None,
                )
            if not rooms_for(entity).filter(pk=room.pk).exists():
                raise serializers.ValidationError({
                    "room": "Cette salle n'est pas proposée à votre entité."
                })
            if occupied(room, start_date, end_date, self.instance):
                raise serializers.ValidationError({
                    "room": "Cette salle est déjà occupée à ces dates."
                })
            if not attrs.get("location", getattr(self.instance, "location", "")):
                attrs["location"] = room.name

        if start_date and end_date:

            if end_date < start_date:

                raise serializers.ValidationError({
                    "end_date":
                    "La date de fin doit être supérieure "
                    "ou égale à la date de début."
                })

        return attrs

# Serializer de décision N2

class N2DecisionSerializer(serializers.Serializer):

    decision = serializers.ChoiceField(
        choices=["APPROVED", "REJECTED"]
    )

    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=5000
    )

    allocated_resources = serializers.CharField(required=False, allow_blank=True, default="", max_length=5000)

    allocated_budget = serializers.DecimalField(
        max_digits=14, decimal_places=2, min_value=0, required=False
    )

    budget_code = serializers.CharField(
        max_length=100, required=False, allow_blank=True
    )

    def validate(self, attrs):

        decision = attrs["decision"]

        comment = attrs.get("comment", "").strip()

        if decision == "REJECTED" and not comment:

            raise serializers.ValidationError({
                "comment": "Le motif du refus est obligatoire."
            })

        resources = attrs.get("allocated_resources", "").strip()
        if decision == "APPROVED":
            errors = {}
            if not comment:
                errors["comment"] = "L’avis scientifique est obligatoire."
            if not resources:
                errors["allocated_resources"] = "Précisez les ressources, ou indiquez Aucune."
            if errors:
                raise serializers.ValidationError(errors)
        attrs["allocated_resources"] = resources if decision == "APPROVED" else ""
        attrs["comment"] = comment

        return attrs

class N3DecisionSerializer(serializers.Serializer):

    decision = serializers.ChoiceField(
        choices=["APPROVED", "REJECTED"]
    )

    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=5000
    )

    allocated_budget = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=0,
        required=False
    )

    budget_code = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True
    )

    def validate(self, attrs):

        decision = attrs["decision"]
        comment = attrs.get("comment", "").strip()
        budget = attrs.get("allocated_budget")
        budget_code = attrs.get("budget_code", "").strip()

        if decision == "REJECTED":
            if not comment:
                raise serializers.ValidationError({
                    "comment": "Le motif du refus est obligatoire."
                })

        if decision == "APPROVED":

            errors = {}

            if budget is None:
                errors["allocated_budget"] = (
                    "Le budget accordé est obligatoire."
                )

            if not budget_code:
                errors["budget_code"] = (
                    "Le code budgétaire est obligatoire."
                )

            if errors:
                raise serializers.ValidationError(errors)

        attrs["comment"] = comment
        attrs["budget_code"] = budget_code

        return attrs


class N1DecisionSerializer(serializers.Serializer):

    decision = serializers.ChoiceField(choices=["APPROVED", "REJECTED"])

    comment = serializers.CharField(
        max_length=5000,
        error_messages={
            "required": "L'avis motivé est obligatoire.",
            "blank": "L'avis motivé est obligatoire.",
        },
    )
