
import uuid

from django.utils.text import slugify
from django.db import transaction
from accounts.models import Institution
from .models import Validation
from .permissions import IsN2Validator
from .serializers import N2DecisionSerializer
from rest_framework import viewsets, status
from rest_framework.exceptions import ValidationError
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import UserProfile

from django.db.models import Q

from . import workflow
from .rooms import occupied
from .permissions import IsN1Validator
from .serializers import N1DecisionSerializer
from .models import Event
from .serializers import M1EventSerializer
from .permissions import IsEventOrganizer

from .serializers import (
    M1EventSerializer,
    N2DecisionSerializer,
    N3DecisionSerializer
)

from .permissions import (
    IsEventOrganizer,
    IsN2Validator,
    IsN3Validator
)

from django.utils import timezone
class M1EventViewSet(viewsets.ModelViewSet):

    serializer_class = M1EventSerializer

    permission_classes = [IsEventOrganizer]

    http_method_names = [
        "get",
        "post",
        "patch",
        "head",
        "options",
    ]

    # ==========================================
    # 1. Recuperer mes manifestations
    # ==========================================

    def get_queryset(self):

        user = self.request.user

        if not user.is_authenticated:
            return Event.objects.none()

        return (
            Event.objects
            .filter(organizer=user)
            .select_related("organizer", "institution")
            .prefetch_related("validations")
            .order_by("-created_at")
        )

    # ==========================================
    # 2. Creer une manifestation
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
                "institution":
                "Votre profil doit être associé à une institution."
            })

        entity = profile.institution

        chosen = serializer.validated_data.pop("entity", None)

        if chosen:

            entity = next(
                (e for e in workflow.allowed_entities(user) if e.id == chosen),
                None
            )

            if entity is None:
                raise ValidationError({
                    "entity": "Entité non autorisée pour votre profil."
                })

        title = serializer.validated_data["title"]

        base_slug = slugify(title) or "manifestation"

        unique_slug = (
            f"{base_slug[:240]}-{uuid.uuid4().hex}"
        )

        serializer.save(
            organizer=user,
            institution=entity,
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
                "status":
                "Cette manifestation ne peut pas être "
                "modifiée dans son état actuel."
            })

        serializer.instance = event

        chosen = serializer.validated_data.pop("entity", None)

        if chosen:
            entity = next(
                (e for e in workflow.allowed_entities(self.request.user)
                 if e.id == chosen),
                None
            )
            if entity is None:
                raise ValidationError({
                    "entity": "Entité non autorisée pour votre profil."
                })
            event.institution = entity

        # Revalider les donnees apres verrouillage

        serializer.validate(serializer.validated_data)

        serializer.save()

    # ==========================================
    # 4. Soumettre une manifestation a N2
    # ==========================================

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit(self, request, pk=None):

        event = self.get_object()

        event = Event.objects.select_for_update().get(
            pk=event.pk,
            organizer=request.user
        )

        # Verifier le statut actuel

        if event.status != Event.Status.DRAFT:
            return Response(
                {
                    "error":
                    "Cette manifestation ne peut pas être soumise."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verifier les informations obligatoires

        errors = {}

        if not event.title.strip():
            errors["title"] = "Le titre est obligatoire."

        if not event.location.strip():
            errors["location"] = "Le lieu est obligatoire."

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
                errors["end_date"] = "Date de fin invalide."

        if not event.objectives.strip() and not event.documents.exists():
            errors["objectives"] = (
                "Les objectifs sont obligatoires."
            )

        if event.estimated_budget < 0:
            errors["estimated_budget"] = "Budget invalide."

        # Refuser un dossier incomplet

        if errors:
            return Response(
                errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        # Type de la liste fixe et delai minimal (RG-02, RG-14)

        if (
            event.room and event.start_date and event.end_date
            and occupied(event.room, event.start_date, event.end_date, event)
        ):
            return Response(
                {"room": "Cette salle est déjà occupée à ces dates."},
                status=status.HTTP_400_BAD_REQUEST
            )

        late = workflow.deposit_error(event)

        if late:
            return Response(late, status=status.HTTP_400_BAD_REQUEST)

        # Transmettre au premier niveau du circuit

        level = workflow.first_level(event)

        event.status = workflow.PENDING[level]
        event.submitted_at = timezone.now()

        event.save(
            update_fields=["status", "submitted_at", "updated_at"]
        )

        return Response(
            {
                "message":
                f"Manifestation soumise au niveau {level}.",

                "warnings": workflow.all_warnings(event),

                "event":
                self.get_serializer(event).data
            },
            status=status.HTTP_200_OK
        )

class N2ValidationViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = M1EventSerializer

    permission_classes = [IsN2Validator]

    # Récupérer la faculté du responsable

    def get_faculty(self):

        profile = UserProfile.objects.filter(
            user=self.request.user
        ).select_related("institution").first()

        if not profile or not profile.institution:

            raise ValidationError({
                "institution": "Votre profil doit être associé à une faculté."
            })

        institution = profile.institution

        if institution.type != Institution.InstitutionType.FACULTY:

            raise ValidationError({
                "institution": "Le responsable N2 doit appartenir à une faculté."
            })

        return institution

    # Récupérer les institutions de la faculté

    def get_institution_ids(self):

        faculty = self.get_faculty()

        institution_ids = {faculty.id}

        pending = [faculty.id]

        while pending:

            children = list(
                Institution.objects.filter(
                    parent_id__in=pending
                ).exclude(
                    id__in=institution_ids
                ).values_list("id", flat=True)
            )

            institution_ids.update(children)

            pending = children

        return institution_ids

    # Afficher les dossiers de la faculté

    def get_queryset(self):

        institution_ids = self.get_institution_ids()

        return Event.objects.filter(

            institution_id__in=institution_ids,

            status=Event.Status.PENDING_N2

        ).exclude(

            Q(organizer=self.request.user)
            & ~Q(institution__type=Institution.InstitutionType.FACULTY)

        ).select_related(

            "organizer",
            "institution"

        ).prefetch_related(

            "validations"

        ).order_by("-created_at")

    # Accepter ou refuser une manifestation

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def decision(self, request, pk=None):

        serializer = N2DecisionSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        # Verrouiller le dossier pendant la décision

        event = self.get_queryset().select_for_update(
            of=("self",)
        ).filter(pk=pk).first()

        if not event:

            return Response(
                {
                    "error": "Dossier inaccessible ou déjà traité."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        decision = serializer.validated_data["decision"]

        comment = serializer.validated_data["comment"]

        # Dernier niveau pour les manifestations locales : N2 attribue
        # alors le code budgetaire et la publication suit.

        approved = decision == Validation.Decision.APPROVED
        final = approved and workflow.next_level(event, "N2") is None
        budget = serializer.validated_data.get("allocated_budget")
        code = serializer.validated_data.get("budget_code", "").strip()

        if final and (budget is None or not code):
            raise ValidationError({
                "budget_code":
                "Le budget accordé et le code budgétaire sont obligatoires."
            })

        # Enregistrer la décision dans PostgreSQL

        Validation.objects.create(
            allocated_budget=budget if final else None,
            budget_code=code if final else "",

            event=event,

            validator=request.user,

            level=Validation.Level.N2,

            decision=decision,

            comment=comment,
            allocated_resources=serializer.validated_data["allocated_resources"]

        )

        # Si la faculté accepte

        if final:

            event.status = Event.Status.PUBLISHED
            event.approved_budget = budget
            event.budget_code = code
            event.published_at = timezone.now()

            message = "Manifestation validée par la faculté et publiée."

        elif approved:

            event.status = Event.Status.PENDING_N3

            message = (
                "Manifestation acceptée par la faculté "
                "et transmise au rectorat."
            )

        # Si la faculté refuse

        else:

            event.status = Event.Status.DRAFT

            message = (
                "Manifestation refusée. "
                "Le dossier est retourné à l'organisateur."
            )

        event.save(
            update_fields=[
                "status", "approved_budget", "budget_code",
                "published_at", "updated_at"
            ]
        )

        # Recharger les données et l'historique

        event.refresh_from_db()

        return Response(

            {
                "message": message,
                "event": M1EventSerializer(event).data
            },

            status=status.HTTP_200_OK
        )

class N3ValidationViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = M1EventSerializer
    permission_classes = [IsN3Validator]

    # Récupérer l'université du responsable N3
    def get_university(self):

        profile = UserProfile.objects.filter(
            user=self.request.user
        ).select_related("institution").first()

        if not profile or not profile.institution:
            raise ValidationError({
                "institution": "Votre profil doit être associé à une université."
            })

        university = profile.institution

        if university.type != Institution.InstitutionType.UNIVERSITY:
            raise ValidationError({
                "institution": "Le responsable N3 doit appartenir à une université."
            })

        return university

    # Récupérer les facultés, départements et laboratoires
    def get_institution_ids(self):

        university = self.get_university()

        institution_ids = {university.id}
        pending = [university.id]

        while pending:

            children = list(
                Institution.objects.filter(
                    parent_id__in=pending
                ).exclude(
                    id__in=institution_ids
                ).values_list("id", flat=True)
            )

            institution_ids.update(children)
            pending = children

        return institution_ids

    # Afficher uniquement les dossiers acceptés par N2
    def get_queryset(self):

        return Event.objects.filter(
            institution_id__in=self.get_institution_ids(),
            status=Event.Status.PENDING_N3
        ).exclude(
            Q(organizer=self.request.user)
            & ~Q(institution__type=Institution.InstitutionType.UNIVERSITY)
        ).select_related(
            "organizer",
            "institution"
        ).prefetch_related(
            "validations"
        ).order_by("-created_at")

    # Décision finale du rectorat
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def decision(self, request, pk=None):

        serializer = N3DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        event = self.get_queryset().select_for_update(
            of=("self",)
        ).filter(pk=pk).first()

        if not event:
            return Response(
                {"error": "Dossier inaccessible ou déjà traité."},
                status=status.HTTP_404_NOT_FOUND
            )

        data = serializer.validated_data
        decision = data["decision"]
        comment = data["comment"]

        if decision == Validation.Decision.APPROVED:

            budget = data["allocated_budget"]
            budget_code = data["budget_code"]

            Validation.objects.create(
                event=event,
                validator=request.user,
                level=Validation.Level.N3,
                decision=decision,
                comment=comment,
                allocated_budget=budget,
                budget_code=budget_code
            )

            event.approved_budget = budget
            event.budget_code = budget_code
            event.status = Event.Status.PUBLISHED
            event.published_at = timezone.now()

            message = (
                "Manifestation validée par le rectorat "
                "et publiée avec succès."
            )

        else:

            Validation.objects.create(
                event=event,
                validator=request.user,
                level=Validation.Level.N3,
                decision=decision,
                comment=comment
            )

            event.status = Event.Status.DRAFT
            event.approved_budget = None
            event.budget_code = ""
            event.published_at = None

            message = (
                "Manifestation refusée par le rectorat. "
                "Le dossier est retourné à l'organisateur."
            )

        event.save()
        event.refresh_from_db()

        return Response(
            {
                "message": message,
                "event": M1EventSerializer(event).data
            },
            status=status.HTTP_200_OK
        )


class N1ValidationViewSet(viewsets.ReadOnlyModelViewSet):
    """Chef de departement (N1) ou directeur de laboratoire (N4)."""

    serializer_class = M1EventSerializer
    permission_classes = [IsN1Validator]

    def get_queryset(self):
        profile = UserProfile.objects.filter(user=self.request.user).first()
        if not profile or not profile.institution_id:
            return Event.objects.none()
        return Event.objects.filter(
            institution_id=profile.institution_id,
            status=Event.Status.PENDING_N1,
        ).exclude(
            organizer=self.request.user
        ).select_related(
            "organizer", "institution"
        ).prefetch_related("validations").order_by("-created_at")

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def decision(self, request, pk=None):
        serializer = N1DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = self.get_queryset().select_for_update(
            of=("self",)
        ).filter(pk=pk).first()
        if not event:
            return Response(
                {"error": "Dossier inaccessible ou déjà traité."},
                status=status.HTTP_404_NOT_FOUND,
            )
        decision = serializer.validated_data["decision"]
        Validation.objects.create(
            event=event,
            validator=request.user,
            level=Validation.Level.N1,
            decision=decision,
            comment=serializer.validated_data["comment"],
        )
        if decision == Validation.Decision.APPROVED:
            event.status = Event.Status.PENDING_N2
            message = "Avis favorable : dossier transmis à la faculté."
        else:
            event.status = Event.Status.DRAFT
            message = "Dossier refusé et retourné à l'organisateur."
        event.save(update_fields=["status", "updated_at"])
        return Response({
            "message": message,
            "event": M1EventSerializer(event).data,
        })
