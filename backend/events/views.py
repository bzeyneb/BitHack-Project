import uuid

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from rest_framework import viewsets, status
from rest_framework.exceptions import ValidationError
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import Institution, UserProfile

from .models import Event, Validation

from .serializers import (
    M1EventSerializer,
    N1DecisionSerializer,
    N4DecisionSerializer,
    get_validation_route,
    N2DecisionSerializer,
    N3DecisionSerializer,
    validate_submission_delay
)

from .permissions import (
    IsEventOrganizer,
    IsN1Validator,
    IsN4Validator,
    IsN2Validator,
    IsN3Validator
)


# ==========================================
# M1 : GESTION DES MANIFESTATIONS
# ==========================================

class M1EventViewSet(viewsets.ModelViewSet):

    serializer_class = M1EventSerializer

    permission_classes = [IsEventOrganizer]

    http_method_names = [
        "get",
        "post",
        "patch",
        "delete",
        "head",
        "options",
    ]

    # ==========================================
    # 1. Récupérer mes manifestations
    # ==========================================

    def get_queryset(self):

        user = self.request.user

        if not user.is_authenticated:
            return Event.objects.none()

        return (
            Event.objects
            .filter(organizer=user)
            .select_related(
                "organizer",
                "institution"
            )
            .prefetch_related(
                "validations__validator",
                "themes"
            )
            .order_by("-created_at")
        )

    # ==========================================
    # 2. Créer une manifestation
    # ==========================================

    @transaction.atomic
    def perform_create(self, serializer):

        user = self.request.user

        profile = (
            UserProfile.objects
            .filter(user=user)
            .select_related("institution")
            .first()
        )

        if not profile or not profile.institution:

            raise ValidationError({
                "institution": (
                    "Votre profil doit être associé "
                    "à une institution."
                )
            })

        title = serializer.validated_data["title"]

        base_slug = slugify(title) or "manifestation"

        unique_slug = (
            f"{base_slug[:240]}-{uuid.uuid4().hex}"
        )

        serializer.save(
            organizer=user,
            institution=profile.institution,
            slug=unique_slug,
            status=Event.Status.DRAFT
        )

    # ==========================================
    # 3. Modifier une manifestation
    # ==========================================

    @transaction.atomic
    def perform_update(self, serializer):

        event = (
            Event.objects
            .select_for_update()
            .get(
                pk=serializer.instance.pk,
                organizer=self.request.user
            )
        )

        if event.status != Event.Status.DRAFT:

            raise ValidationError({
                "status": (
                    "Cette manifestation ne peut pas être "
                    "modifiée dans son état actuel."
                )
            })

        serializer.instance = event

        # Revalider après verrouillage

        serializer.validate(
            serializer.validated_data
        )

        if "themes" in serializer.validated_data:

            serializer.validate_themes(
                serializer.validated_data["themes"]
            )

        serializer.save()

    # ==========================================
    # 4. Supprimer un brouillon
    # ==========================================

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):

        event = self.get_object()

        event = (
            Event.objects
            .select_for_update()
            .filter(
                pk=event.pk,
                organizer=request.user
            )
            .first()
        )

        if not event:

            return Response(
                {
                    "error": "Manifestation introuvable."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Seuls les brouillons sont supprimables

        if event.status != Event.Status.DRAFT:

            raise ValidationError({
                "error": (
                    "Seuls les brouillons peuvent "
                    "être supprimés."
                )
            })

        # Protéger l'historique administratif

        if event.submitted_at or event.validations.exists():

            raise ValidationError({
                "error": (
                    "Cette manifestation a déjà été soumise. "
                    "Son historique doit être conservé."
                )
            })

        # Protéger les données des autres modules

        if (
            event.committee_members.exists()
            or event.external_invitations.exists()
            or event.submissions.exists()
            or event.registrations.exists()
            or event.registration_categories.exists()
            or event.notifications.exists()
            or event.audit_logs.exists()
        ):

            raise ValidationError({
                "error": (
                    "Ce brouillon possède des données associées. "
                    "Sa suppression est interdite."
                )
            })

        # Supprimer définitivement le brouillon
        # et ses thématiques associées

        event.delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )

    # ==========================================
    # 5. Soumettre une manifestation
    # ==========================================

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, pk=None):

        event = self.get_object()

        event = (
            Event.objects
            .select_for_update()
            .filter(
                pk=event.pk,
                organizer=request.user
            )
            .first()
        )

        if not event:

            return Response(
                {
                    "error": "Manifestation introuvable."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Vérifier le statut

        if event.status != Event.Status.DRAFT:

            return Response(
                {
                    "error": (
                        "Cette manifestation ne peut pas "
                        "être soumise."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # ======================================
        # Informations obligatoires
        # ======================================

        errors = {}

        # Dossier documentaire obligatoire avant soumission
        if not event.event_documents.exists():
            errors["documents"] = (
                "Ajoutez au moins un document PDF ou Word "
                "avant de soumettre la manifestation."
            )

        if not event.title.strip():

            errors["title"] = (
                "Le titre est obligatoire."
            )

        if not event.location.strip():

            errors["location"] = (
                "Le lieu est obligatoire."
            )

        if not event.start_date:

            errors["start_date"] = (
                "La date de début est obligatoire."
            )

        if not event.end_date:

            errors["end_date"] = (
                "La date de fin est obligatoire."
            )

        if event.start_date and event.end_date:

            if event.end_date < event.start_date:

                errors["end_date"] = (
                    "Date de fin invalide."
                )

        if not event.objectives.strip():

            errors["objectives"] = (
                "Les objectifs sont obligatoires."
            )

        # Vérification du délai réglementaire - RG14
        if event.start_date:
            try:
                validate_submission_delay(event)
            except ValidationError as exc:
                errors.update(exc.detail)

        # Vérification du budget prévisionnel détaillé
        budget_items = list(event.budget_items.all())

        if event.estimated_budget < 0:
            errors["estimated_budget"] = "Budget invalide."

        if not budget_items:
            errors["budget_items"] = "Ajoutez au moins un poste budgétaire."
        else:
            budget_total = sum(item.amount for item in budget_items)
            if budget_total != event.estimated_budget:
                errors["estimated_budget"] = (
                    "Le budget total doit correspondre "
                    "à la somme des postes budgétaires."
                )

        # ======================================
        # Calendrier scientifique
        # ======================================

        calendar = {
            "submission_start": event.submission_start,
            "submission_deadline": event.submission_deadline,
            "review_deadline": event.review_deadline,
            "notification_date": event.notification_date,
        }

        instructions = (
            event.submission_instructions or ""
        ).strip()

        has_call = (
            any(calendar.values())
            or bool(instructions)
        )

        # L'appel à communications est facultatif.
        # S'il est activé, il doit être complet.

        if has_call:

            for field, value in calendar.items():

                if value is None:

                    errors[field] = (
                        "Cette date est obligatoire."
                    )

            if not event.themes.exists():

                errors["themes"] = (
                    "Ajoutez au moins une "
                    "thématique scientifique."
                )

            if not instructions:

                errors["submission_instructions"] = (
                    "Les instructions aux auteurs "
                    "sont obligatoires."
                )

        # ======================================
        # Cohérence chronologique
        # ======================================

        try:

            serializer = self.get_serializer(event)

            serializer.validate({})

        except ValidationError as exc:

            errors.update(exc.detail)

        # ======================================
        # Refuser un dossier incomplet
        # ======================================

        if errors:

            return Response(
                errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        # ======================================
        # Transmission au premier niveau
        # ======================================

        route = get_validation_route(event)
        if not route:
            raise ValidationError({"institution": "Circuit de validation non configuré."})
        for level in route:
            entity = validator_entity(event, level)
            if entity is None:
                raise ValidationError({"institution": f"Entité de validation {level} introuvable."})
            if not UserProfile.objects.filter(
                institution=entity, is_external=False,
                user__is_active=True, user__groups__name=level,
            ).exists():
                raise ValidationError({"institution": f"Aucun responsable actif {level} pour {entity.name}."})
        event.status = f"PENDING_{route[0]}"

        event.submitted_at = timezone.now()

        event.save(
            update_fields=[
                "status",
                "submitted_at",
                "updated_at"
            ]
        )

        return Response(
            {
                "message": (
                    f"Manifestation soumise au niveau {route[0]} avec succès."
                ),

                "event": self.get_serializer(event).data
            },
            status=status.HTTP_200_OK
        )


# ==========================================
# EV-03 : Circuit dynamique
# ==========================================

LEVEL_TYPES = {
    "N1": Institution.InstitutionType.DEPARTMENT,
    "N4": Institution.InstitutionType.LABORATORY,
    "N2": Institution.InstitutionType.FACULTY,
    "N3": Institution.InstitutionType.UNIVERSITY,
}


def validator_entity(event, level):
    institution = event.institution
    visited = set()
    while institution is not None and institution.pk not in visited:
        visited.add(institution.pk)
        if institution.type == LEVEL_TYPES[level]:
            return institution
        institution = institution.parent
    return None


class BaseValidationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = M1EventSerializer
    level = None
    decision_serializer = None

    def get_queryset(self):
        institution_id = self.request.user.profile.institution_id
        ids = {institution_id}
        pending = [institution_id]
        if self.level in ("N2", "N3"):
            while pending:
                pending = list(Institution.objects.filter(
                    parent_id__in=pending
                ).exclude(pk__in=ids).values_list("pk", flat=True))
                ids.update(pending)
        qs = Event.objects.filter(
            institution_id__in=ids, status=f"PENDING_{self.level}"
        ).select_related("organizer", "institution")
        # Le responsable compétent est celui de l'entité la plus proche.
        allowed = []
        for event in qs:
            entity = validator_entity(event, self.level)
            if entity and entity.pk == institution_id:
                allowed.append(event.pk)
        return qs.filter(pk__in=allowed).prefetch_related(
            "validations__validator", "themes", "budget_items"
        ).order_by("-created_at")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def decision(self, request, pk=None):
        event = self.get_queryset().select_for_update(of=("self",)).filter(pk=pk).first()
        if event is None:
            return Response({"error": "Dossier inaccessible ou déjà traité."},
                            status=status.HTTP_404_NOT_FOUND)
        self.check_object_permissions(request, event)
        entity = validator_entity(event, self.level)
        if not entity or entity.pk != request.user.profile.institution_id:
            raise ValidationError({"institution": "Entité de validation incorrecte."})
        route = get_validation_route(event)
        # Les anciens dossiers sans portée peuvent être refusés pour correction.
        serializer = self.decision_serializer(data=request.data,
            context={**self.get_serializer_context(), "event": event})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        approved = data["decision"] == Validation.Decision.APPROVED
        final = False
        if approved:
            if self.level not in route or not event.submitted_at:
                raise ValidationError({"scope": "Circuit invalide. Refusez le dossier pour correction."})
            index = route.index(self.level)
            previous = list(event.validations.filter(
                created_at__gte=event.submitted_at
            ).order_by("created_at", "pk").values_list("level", "decision")) if event.submitted_at else []
            if previous != [(level, Validation.Decision.APPROVED) for level in route[:index]]:
                raise ValidationError({"status": "Historique incomplet. Refusez le dossier pour correction."})
            final = index == len(route) - 1
            if not final and validator_entity(event, route[index + 1]) is None:
                raise ValidationError({"institution": "Prochaine entité de validation introuvable."})
            if final and (data.get("allocated_budget") is None or not data.get("budget_code", "").strip()):
                raise ValidationError({"budget_code": "Budget accordé et code budgétaire obligatoires."})
        budget = data.get("allocated_budget") if final else None
        code = data.get("budget_code", "").strip() if final else ""
        Validation.objects.create(event=event, validator=request.user,
            level=self.level, decision=data["decision"], comment=data.get("comment", "").strip(),
            allocated_resources=data.get("allocated_resources", "") if approved else "",
            allocated_budget=budget, budget_code=code)
        if not approved:
            event.status = Event.Status.DRAFT
            event.approved_budget = None
            event.budget_code = ""
            event.published_at = None
            message = "Manifestation refusée. Dossier retourné à l'organisateur."
        elif final:
            event.status = Event.Status.PUBLISHED
            event.approved_budget = budget
            event.budget_code = code
            event.published_at = timezone.now()
            message = "Manifestation validée et publiée avec succès."
        else:
            next_level = route[index + 1]
            event.status = f"PENDING_{next_level}"
            message = f"Manifestation acceptée et transmise au niveau {next_level}."
        event.save(update_fields=["status", "approved_budget", "budget_code", "published_at", "updated_at"])
        event.refresh_from_db()
        return Response({"message": message, "event": self.get_serializer(event).data})


class N1ValidationViewSet(BaseValidationViewSet):
    permission_classes = [IsN1Validator]
    level = "N1"
    decision_serializer = N1DecisionSerializer


class N4ValidationViewSet(BaseValidationViewSet):
    permission_classes = [IsN4Validator]
    level = "N4"
    decision_serializer = N4DecisionSerializer


class N2ValidationViewSet(BaseValidationViewSet):
    permission_classes = [IsN2Validator]
    level = "N2"
    decision_serializer = N2DecisionSerializer


class N3ValidationViewSet(BaseValidationViewSet):
    permission_classes = [IsN3Validator]
    level = "N3"
    decision_serializer = N3DecisionSerializer