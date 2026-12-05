from decimal import Decimal
from zoneinfo import ZoneInfo
from .services.overlap import build_overlap_warnings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.models import Institution

from .models import (Event, Validation, Theme, EventTypePolicy,
                     SubmissionDelayPolicy, EventBudgetItem)


# ==========================================
# THEMES SCIENTIFIQUES
# ==========================================

class M1ThemeSerializer(serializers.ModelSerializer):

    id = serializers.IntegerField(required=False)

    class Meta:
        model = Theme
        fields = ["id", "name", "description"]

    def validate_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Le nom du thème est obligatoire."
            )

        return value


# ==========================================
# HISTORIQUE DES VALIDATIONS
# ==========================================

class M1ValidationSerializer(serializers.ModelSerializer):

    level_label = serializers.CharField(source="get_level_display", read_only=True)

    validator_name = serializers.CharField(
        source="validator.username",
        read_only=True
    )

    class Meta:
        model = Validation

        fields = [
            "id",
            "level",
            "level_label",
            "decision",
            "comment",
            "allocated_resources",
            "validator_name",
            "allocated_budget",
            "budget_code",
            "created_at",
        ]

        read_only_fields = fields


# ==========================================
# MANIFESTATIONS SCIENTIFIQUES
# ==========================================

class EventBudgetItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventBudgetItem
        fields = ["id", "label", "amount"]
        read_only_fields = ["id"]

    def validate_label(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Le poste budgétaire est obligatoire.")
        return value


class EventTypePolicySerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_event_type_display", read_only=True)

    class Meta:
        model = EventTypePolicy
        fields = ["event_type", "label", "allowed_scopes", "is_active"]


class SubmissionDelayPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = SubmissionDelayPolicy
        fields = ["scope", "minimum_days"]


def validate_submission_delay(event):
    """A appeler dans l'action submit, avant tout changement de statut."""
    policy = EventTypePolicy.objects.filter(event_type=event.event_type, is_active=True).first()
    if not policy or event.scope not in policy.allowed_scopes:
        raise serializers.ValidationError({"scope": "Type ou portée non autorisé. Corrigez le brouillon."})
    delay = SubmissionDelayPolicy.objects.filter(scope=event.scope).first()
    if delay is None:
        raise serializers.ValidationError({"scope": "Délai non configuré par le rectorat."})
    if not event.start_date:
        raise serializers.ValidationError({"start_date": "La date de début est obligatoire."})
    tz = ZoneInfo("Africa/Algiers")
    days = (timezone.localtime(event.start_date, tz).date() - timezone.localdate(timezone=tz)).days
    if days < delay.minimum_days:
        raise serializers.ValidationError({"start_date": f"Délai minimal requis : {delay.minimum_days} jours. Délai disponible : {days} jours."})


def get_validation_route(event):
    """Circuit cible selon l'entite organisatrice et la portee."""
    kind = event.institution.type
    types = Institution.InstitutionType
    if event.scope not in Event.Scope.values:
        return []
    if kind == types.UNIVERSITY:
        return ["N3"]
    routes = {
        types.DEPARTMENT: ["N1", "N2"],
        types.LABORATORY: ["N4", "N2"],
        types.FACULTY: ["N2"],
    }
    route = routes.get(kind, [])
    if route and event.scope != Event.Scope.LOCAL:
        route.append("N3")
    return route


class M1EventSerializer(serializers.ModelSerializer):

    validation_route = serializers.SerializerMethodField()
    current_validation_level = serializers.SerializerMethodField()
    overlap = serializers.SerializerMethodField()

    def get_overlap(self, obj):

        return build_overlap_warnings(
            institution=obj.institution,
            scope=obj.scope,
            start_date=obj.start_date,
            end_date=obj.end_date,
            exclude_event_id=obj.pk,
        )
    def get_validation_route(self, obj):
        return get_validation_route(obj)

    def get_current_validation_level(self, obj):
        return {
            "PENDING_N1": "N1", "PENDING_N4": "N4",
            "PENDING_N2": "N2", "PENDING_N3": "N3",
        }.get(obj.status)


    budget_items = EventBudgetItemSerializer(many=True, required=False)
    scope = serializers.ChoiceField(choices=Event.Scope.choices, required=False, allow_blank=True)
    scope_label = serializers.CharField(source="get_scope_display", read_only=True)
    format_label = serializers.CharField(source="get_format_display", read_only=True)
    minimum_submission_days = serializers.SerializerMethodField()

    def get_minimum_submission_days(self, obj):
        return SubmissionDelayPolicy.objects.filter(scope=obj.scope).values_list("minimum_days", flat=True).first()

    def validate_budget_items(self, value):
        labels = [item["label"].casefold() for item in value]
        if len(labels) != len(set(labels)):
            raise serializers.ValidationError("Les postes budgétaires doivent être distincts.")
        total = sum((item["amount"] for item in value), Decimal("0.00"))
        if total > Decimal("999999999999.99"):
            raise serializers.ValidationError("Le budget total dépasse la limite autorisée.")
        return value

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

    themes = M1ThemeSerializer(
        many=True,
        required=False
    )

    class Meta:

        model = Event

        fields = [
            "id",
            "title",
            "slug",
            "event_type",
            "event_type_label",
            "scope",
            "scope_label",
            "format",
            "format_label",
            "minimum_submission_days",
            "budget_items",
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
            "validation_route",
            "current_validation_level",
            "validations",

            # Thématiques scientifiques
            "themes",

            # Appel à communications
            "submission_start",
            "submission_deadline",
            "review_deadline",
            "notification_date",
            "submission_instructions",

            # Historique
            "submitted_at",
            "published_at",
            "created_at",
            "updated_at",
            "overlap",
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

    # ======================================
    # ORGANISATEUR
    # ======================================

    def get_organizer_name(self, obj):

        return (
            obj.organizer.get_full_name()
            or obj.organizer.username
        )

    # ======================================
    # TITRE
    # ======================================

    def validate_title(self, value):

        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Le titre est obligatoire."
            )

        return value

    # ======================================
    # BUDGET
    # ======================================

    def validate_estimated_budget(self, value):

        if value < 0:
            raise serializers.ValidationError(
                "Le budget ne peut pas être négatif."
            )

        return value

    # ======================================
    # VALIDATION DES THEMES
    # ======================================

    def validate_themes(self, value):

        names = set()
        ids = set()

        existing = {}

        if self.instance:
            existing = {
                theme.id: theme
                for theme in self.instance.themes.all()
            }

        for theme in value:

            name = theme["name"].strip().casefold()
            theme_id = theme.get("id")

            if name in names:
                raise serializers.ValidationError(
                    "Deux thèmes ne peuvent pas avoir le même nom."
                )

            names.add(name)

            if theme_id is not None:

                if theme_id not in existing:
                    raise serializers.ValidationError(
                        "Ce thème n'appartient pas à cette manifestation."
                    )

                if theme_id in ids:
                    raise serializers.ValidationError(
                        "Un thème ne peut pas être envoyé deux fois."
                    )

                ids.add(theme_id)

                old_theme = existing[theme_id]

                if (
                    old_theme.name != theme["name"]
                    and old_theme.submissions.exists()
                ):
                    raise serializers.ValidationError(
                        "Impossible de renommer un thème "
                        "associé à des soumissions."
                    )

        # Protéger les thèmes utilisés par M3

        for theme_id, theme in existing.items():

            if (
                theme_id not in ids
                and theme.submissions.exists()
            ):
                raise serializers.ValidationError(
                    f"Le thème '{theme.name}' est utilisé "
                    "par des soumissions et ne peut pas être supprimé."
                )

        return value

    # ======================================
    # VALIDATION DES DATES
    # ======================================

    def validate(self, attrs):

        def get_value(field):
            return attrs.get(
                field,
                getattr(self.instance, field, None)
            )

        start_date = get_value("start_date")
        end_date = get_value("end_date")

        submission_start = get_value("submission_start")
        submission_deadline = get_value("submission_deadline")
        review_deadline = get_value("review_deadline")
        notification_date = get_value("notification_date")

        errors = {}

        event_type = get_value("event_type")
        policy = EventTypePolicy.objects.filter(event_type=event_type, is_active=True).first()
        if not policy or not policy.allowed_scopes:
            errors["event_type"] = "Choisissez un type officiel actif."
        else:
            scopes = policy.allowed_scopes
            scope = attrs.get("scope", "" if "event_type" in attrs and self.instance and event_type != self.instance.event_type else get_value("scope"))
            if len(scopes) == 1:
                if "scope" in attrs and scope and scope != scopes[0]:
                    errors["scope"] = "La portée ne correspond pas au type choisi."
                attrs["scope"] = scopes[0]
            elif scope not in scopes:
                errors["scope"] = "Choisissez une portée autorisée pour ce type."
            else:
                attrs["scope"] = scope

        if "budget_items" in attrs:
            attrs["estimated_budget"] = sum((item["amount"] for item in attrs["budget_items"]), Decimal("0.00"))
        elif self.instance and self.instance.budget_items.exists():
            attrs["estimated_budget"] = sum(self.instance.budget_items.values_list("amount", flat=True), Decimal("0.00"))

        if start_date and end_date:

            if end_date < start_date:
                errors["end_date"] = (
                    "La date de fin doit être supérieure "
                    "ou égale à la date de début."
                )

        if submission_start and submission_deadline:

            if submission_deadline < submission_start:
                errors["submission_deadline"] = (
                    "La clôture doit être postérieure "
                    "ou égale à l'ouverture des soumissions."
                )

        if submission_deadline and review_deadline:

            if review_deadline < submission_deadline:
                errors["review_deadline"] = (
                    "La fin des évaluations doit être "
                    "postérieure ou égale à la clôture."
                )

        if review_deadline and notification_date:

            if notification_date < review_deadline:
                errors["notification_date"] = (
                    "La notification doit être postérieure "
                    "ou égale à la fin des évaluations."
                )

        # Vérifier l'ordre même si une date intermédiaire manque

        calendar = [
            ("submission_start", submission_start),
            ("submission_deadline", submission_deadline),
            ("review_deadline", review_deadline),
            ("notification_date", notification_date),
        ]

        previous_date = None

        for field, value in calendar:

            if value is None:
                continue

            if previous_date and value < previous_date:
                errors.setdefault(
                    field,
                    "Respectez l'ordre chronologique du calendrier."
                )

            previous_date = value

            if start_date and value > start_date:
                errors[field] = (
                    "Cette date ne peut pas être postérieure "
                    "au début de la manifestation."
                )

        if errors:
            raise serializers.ValidationError(errors)

        return attrs

    # ======================================
    # CREATION
    # ======================================

    @transaction.atomic
    def create(self, validated_data):

        budget_items = validated_data.pop("budget_items", [])
        themes_data = validated_data.pop("themes", [])

        event = super().create(validated_data)
        EventBudgetItem.objects.bulk_create([EventBudgetItem(event=event, **item) for item in budget_items])

        for theme_data in themes_data:

            theme_data.pop("id", None)

            Theme.objects.create(
                event=event,
                **theme_data
            )

        return event

    # ======================================
    # MODIFICATION
    # ======================================

    @transaction.atomic
    def update(self, instance, validated_data):

        budget_items = validated_data.pop("budget_items", None)
        themes_data = validated_data.pop("themes", None)

        event = super().update(
            instance,
            validated_data
        )

        if budget_items is not None:
            event.budget_items.all().delete()
            EventBudgetItem.objects.bulk_create([EventBudgetItem(event=event, **item) for item in budget_items])
            if hasattr(event, "_prefetched_objects_cache"):
                event._prefetched_objects_cache = {}

        if themes_data is not None:

            existing = {
                theme.id: theme
                for theme in event.themes.select_for_update()
            }

            retained_ids = {
                theme["id"]
                for theme in themes_data
                if theme.get("id") is not None
            }

            # Supprimer uniquement les thèmes retirés

            for theme_id, theme in existing.items():

                if theme_id not in retained_ids:

                    if theme.submissions.exists():
                        raise serializers.ValidationError({
                            "themes": (
                                f"Le thème '{theme.name}' "
                                "est associé à des soumissions."
                            )
                        })

                    theme.delete()

            # Modifier les thèmes existants

            for theme_data in themes_data:

                theme_id = theme_data.get("id")

                if theme_id is None:
                    continue

                theme = existing.get(theme_id)

                if theme is None:
                    raise serializers.ValidationError({
                        "themes": "Thème introuvable."
                    })

                if theme.name != theme_data["name"]:

                    if theme.submissions.exists():
                        raise serializers.ValidationError({
                            "themes": (
                                "Impossible de renommer un thème "
                                "associé à des soumissions."
                            )
                        })

                    if event.themes.exclude(
                        pk=theme.pk
                    ).filter(
                        name=theme_data["name"]
                    ).exists():
                        raise serializers.ValidationError({
                            "themes": (
                                "Ce nom de thème est déjà utilisé."
                            )
                        })

                theme.name = theme_data["name"]

                theme.description = theme_data.get(
                    "description",
                    theme.description
                )

                theme.save(
                    update_fields=["name", "description"]
                )

            # Ajouter les nouveaux thèmes

            for theme_data in themes_data:

                if theme_data.get("id") is None:

                    if event.themes.filter(
                        name=theme_data["name"]
                    ).exists():
                        raise serializers.ValidationError({
                            "themes": (
                                "Ce nom de thème est déjà utilisé."
                            )
                        })

                    Theme.objects.create(
                        event=event,
                        name=theme_data["name"],
                        description=theme_data.get(
                            "description", ""
                        )
                    )

            # Actualiser les relations mises en cache

            if hasattr(event, "_prefetched_objects_cache"):
                event._prefetched_objects_cache = {}

        return event


# ==========================================
# DECISION N2
# ==========================================

class FirstLevelDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=Validation.Decision.choices)
    comment = serializers.CharField(required=False, allow_blank=True, default="", max_length=5000)

    def validate(self, attrs):
        comment = attrs.get("comment", "").strip()
        if not comment:
            message = (
                "Le motif du refus est obligatoire."
                if attrs["decision"] == Validation.Decision.REJECTED
                else "L'avis scientifique motivé est obligatoire."
            )
            raise serializers.ValidationError({"comment": message})
        attrs["comment"] = comment
        return attrs


class N1DecisionSerializer(FirstLevelDecisionSerializer):
    pass


class N4DecisionSerializer(FirstLevelDecisionSerializer):
    pass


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

    allocated_resources = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=5000
    )

    allocated_budget = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0"), required=False)
    budget_code = serializers.CharField(max_length=100, required=False, allow_blank=True)

    def validate(self, attrs):

        decision = attrs["decision"]
        comment = attrs.get("comment", "").strip()

        if decision == "REJECTED" and not comment:

            raise serializers.ValidationError({
                "comment": "Le motif du refus est obligatoire."
            })

        resources = attrs.get(
            "allocated_resources", ""
        ).strip()

        if decision == "APPROVED":

            errors = {}

            if not comment:
                errors["comment"] = (
                    "L’avis scientifique est obligatoire."
                )

            if not resources:
                errors["allocated_resources"] = (
                    "Précisez les ressources, ou indiquez Aucune."
                )

            event = self.context.get("event")
            if event is not None and get_validation_route(event)[-1:] == ["N2"]:
                if attrs.get("allocated_budget") is None:
                    errors["allocated_budget"] = "Le budget accordé est obligatoire."
                if not attrs.get("budget_code", "").strip():
                    errors["budget_code"] = "Le code budgétaire est obligatoire."

            if errors:
                raise serializers.ValidationError(errors)

        attrs["allocated_resources"] = (
            resources if decision == "APPROVED" else ""
        )

        attrs["comment"] = comment

        return attrs


# ==========================================
# DECISION N3
# ==========================================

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

        budget_code = attrs.get(
            "budget_code", ""
        ).strip()

        if decision == "REJECTED":

            if not comment:
                raise serializers.ValidationError({
                    "comment": "Le motif du refus est obligatoire."
                })

        if decision == "APPROVED":

            errors = {}

            if not comment:
                errors["comment"] = "L'avis motivé du rectorat est obligatoire."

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