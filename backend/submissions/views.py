from .revision import RevisionSerializer, submit_revision
from .serializers import DecisionSerializer
from urllib.parse import urlencode
from .serializers import (
    ReviewCreateSerializer,
    ReviewDetailSerializer
)
from .report_service import generate_anonymous_report
from events.models import Event
from .models import Review
from django.utils import timezone
from django.http import FileResponse
from django.db.models import F

from rest_framework.reverse import reverse
from rest_framework.exceptions import NotFound, PermissionDenied
from django.http import FileResponse

from .receipt_service import generate_submission_receipt
from .download_security import (
    generate_download_token,
    verify_download_token,
    DOWNLOAD_TOKEN_MAX_AGE,
)
from django.db.models import Prefetch, Count, Q, Avg
from .throttles import AnonymityCheckThrottle
from decimal import Decimal, ROUND_HALF_UP

from .serializers import (
    CommitteeSubmissionListSerializer,
    CommitteeSubmissionDetailSerializer
)
from .pdf_security import sanitize_anonymous_pdf
from .services import assign_reviewers
from .permissions import IsCommitteePresident
from events.models import CommitteeMember
import json
from rest_framework import mixins
from .models import ReviewAssignment
from .serializers import ReviewerAssignmentSerializer
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import (
    MultiPartParser,
    FormParser,
    JSONParser,
)
from events.models import Event, CommitteeMember
from .models import Submission, ReviewAssignment, Review
from django.utils import timezone
from rest_framework.exceptions import ValidationError, NotFound
from rest_framework.exceptions import ValidationError

from .models import Submission

from .serializers import (
    SubmissionCreateSerializer,
    SubmissionDetailSerializer,
)

from .permissions import (
    CanSubmitArticle,
    IsSubmissionOwner,
)
from accounts.models import Institution
from rest_framework.permissions import IsAuthenticated
from core.models import AuditLog, Notification
from .serializers import SubmissionInstitutionSerializer

from rest_framework.permissions import AllowAny

from .serializers import PublicCallForPapersSerializer


# ==========================================
# AUTHOR SUBMISSION VIEWSET
# ==========================================

class SubmissionViewSet(viewsets.ModelViewSet):

    permission_classes = [
        CanSubmitArticle,
        IsSubmissionOwner,
    ]

    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]

    http_method_names = [
        "get",
        "post",
        "head",
        "options",
    ]

    # Return only the current user's submissions
    def get_queryset(self):

        return Submission.objects.filter(
            submitted_by=self.request.user
        ).select_related(
            "event",
            "theme",
        ).prefetch_related(
            "authors__institution"
        ).order_by("-submitted_at")

    # Select serializer according to action
    def get_serializer_class(self):

        if self.action == "create":
            return SubmissionCreateSerializer

        return SubmissionDetailSerializer

    # Create a scientific submission
    def create(self, request, *args, **kwargs):

        # Handle authors sent as JSON in FormData
        if hasattr(request.data, "getlist"):
            data = {
                key: request.data.get(key)
                for key in request.data.keys()
            }
        else:
            data = request.data.copy()

        authors = data.get("authors")

        if isinstance(authors, str):
            try:
                data["authors"] = json.loads(authors)

            except (ValueError, TypeError):
                raise ValidationError({
                    "authors": "Format JSON invalide."
                })

        serializer = self.get_serializer(data=data)

        serializer.is_valid(raise_exception=True)

        submission = serializer.save()

        response_serializer = SubmissionDetailSerializer(
            submission,
            context=self.get_serializer_context()
        )

        return Response(
            {
                "message": "Communication soumise avec succès.",
                "submission": response_serializer.data,
                "anonymity_report": serializer.anonymity_report,
            },
            status=status.HTTP_201_CREATED,
            headers={
                "Cache-Control": "private, no-store"
            }
        )
         # Preliminary anonymity analysis
    @action(
        detail=False,
        methods=["post"],
        url_path="check-anonymity",
        throttle_classes=[AnonymityCheckThrottle]
    )
    def check_anonymity(self, request):

        # Handle multipart form data
        if hasattr(request.data, "getlist"):
            data = {
                key: request.data.get(key)
                for key in request.data.keys()
            }
        else:
            data = request.data.copy()

        # Decode authors sent as JSON
        authors = data.get("authors")

        if isinstance(authors, str):

            try:
                data["authors"] = json.loads(authors)

            except (ValueError, TypeError):
                raise ValidationError({
                    "authors": "Format JSON invalide."
                })

        # Enable preliminary analysis on the server only
        context = self.get_serializer_context()

        context["anonymity_check_only"] = True

        serializer = SubmissionCreateSerializer(
            data=data,
            context=context
        )

        serializer.is_valid(raise_exception=True)

        report = serializer.anonymity_report

        # No serializer.save() here
        response = Response(
            {
                "analysis_completed": True,
                "can_submit": (
                    report["risk_level"] != "HIGH"
                ),
                "anonymity_report": report,
                "message": (
                    "Analyse préliminaire terminée. "
                    "Une nouvelle vérification sera effectuée "
                    "lors de la soumission finale."
                )
            },
            status=status.HTTP_200_OK
        )

        response["Cache-Control"] = "private, no-store"

        return response

    # Version revisee apres « revision mineure »
    @action(detail=True, methods=["post"])
    def revision(self, request, pk=None):

        submission = self.get_object()
        serializer = RevisionSerializer(
            data=request.data, context={"submission": submission}
        )
        serializer.is_valid(raise_exception=True)
        submission = submit_revision(
            submission_id=submission.id,
            actor=request.user,
            data=serializer.validated_data,
        )
        return Response(
            SubmissionDetailSerializer(
                submission, context=self.get_serializer_context()
            ).data
        )

    # Submission receipt
    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):

        submission = self.get_object()

        return Response({
            "reference": str(submission.reference),
            "title": submission.title,
            "event": submission.event.title,
            "author": request.user.get_full_name()
                      or request.user.username,
            "submitted_at": submission.submitted_at,
            "status": submission.status,
            "message": (
                "Votre communication a bien été enregistrée."
            ),
        })
    

    # ==========================================
    # SECURE SUBMISSION RECEIPT PDF
    # ==========================================

    @action(
        detail=True,
        methods=["get"],
        url_path="receipt-pdf"
    )
    def receipt_pdf(self, request, pk=None):

        # Verify submission ownership
        submission = self.get_object()

        # Generate the PDF in memory
        pdf_buffer = generate_submission_receipt(
            submission
        )

        filename = (
            f"accuse-reception-"
            f"{submission.reference}.pdf"
        )

        response = FileResponse(
            pdf_buffer,
            as_attachment=True,
            filename=filename,
            content_type="application/pdf"
        )

        # Security headers
        response["Cache-Control"] = "private, no-store"

        response["X-Content-Type-Options"] = "nosniff"

        response["Referrer-Policy"] = "no-referrer"

        return response


    
    # ======================================
    # ANONYMOUS EVALUATION REPORT
    # ======================================

    @action(
        detail=True,
        methods=["get"],
        url_path="report"
    )
    def report(self, request, pk=None):

        # Verify submission ownership
        submission = self.get_object()

        # Generate anonymous evaluation report
        report_data = generate_anonymous_report(
            submission_id=submission.id,
            actor=request.user
        )

        response = Response(
            report_data,
            status=status.HTTP_200_OK
        )

        # Protect sensitive scientific information
        response["Cache-Control"] = "private, no-store"

        return response


    

# ==========================================
# COMMITTEE PRESIDENT DASHBOARD
# ==========================================

class CommitteeSubmissionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet
):

    permission_classes = [
        CanSubmitArticle,
        IsCommitteePresident
    ]

    http_method_names = [
        "get",
        "post",
        "head",
        "options"
    ]

    def get_president_events(self):

        return Event.objects.filter(
            committee_members__user=self.request.user,
            committee_members__role=(
                CommitteeMember.Role.PRESIDENT
            ),
            committee_members__invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        ).distinct()

    def get_queryset(self):

        queryset = Submission.objects.filter(

            event__in=self.get_president_events()

        ).select_related(

            "event",
            "theme",
            "submitted_by"

        ).prefetch_related(

            "authors__institution",

            Prefetch(
                "review_assignments",
                queryset=ReviewAssignment.objects.select_related(
                    "reviewer__user",
                    "reviewer__affiliation",
                    "review"
                )
            )

        ).order_by("-submitted_at")

        # Apply filters only to list requests
        if self.action == "list":

            event_id = self.request.query_params.get("event")

            submission_status = self.request.query_params.get(
                "status"
            )

            decision = self.request.query_params.get(
                "decision"
            )

            search = self.request.query_params.get(
                "search", ""
            ).strip()

            # Filter by event
            if event_id:

                try:
                    event_id = int(event_id)

                    if event_id <= 0:
                        raise ValueError

                except (ValueError, TypeError):

                    raise ValidationError({
                        "event": "Identifiant invalide."
                    })

                queryset = queryset.filter(
                    event_id=event_id
                )

            # Filter by submission status
            if submission_status:

                if submission_status not in Submission.Status.values:

                    raise ValidationError({
                        "status": "Statut invalide."
                    })

                queryset = queryset.filter(
                    status=submission_status
                )

            # Filter by decision
            if decision:

                if decision not in Submission.Decision.values:

                    raise ValidationError({
                        "decision": "Décision invalide."
                    })

                queryset = queryset.filter(
                    decision=decision
                )

            # Search scientific submissions
            if search:

                queryset = queryset.filter(
                    Q(title__icontains=search)
                    | Q(abstract__icontains=search)
                    | Q(keywords__icontains=search)
                    | Q(theme__name__icontains=search)
                )

        return queryset

    def get_serializer_class(self):

        if self.action == "retrieve":

            return CommitteeSubmissionDetailSerializer

        return CommitteeSubmissionListSerializer

    # ======================================
    # DASHBOARD STATISTICS
    # ======================================

    @action(
        detail=False,
        methods=["get"],
        url_path="dashboard"
    )
    def dashboard(self, request):

        event_id = request.query_params.get("event")

        if not event_id:

            raise ValidationError({
                "event": "L'identifiant de l'événement est obligatoire."
            })

        try:

            event_id = int(event_id)

            if event_id <= 0:
                raise ValueError

        except (ValueError, TypeError):

            raise ValidationError({
                "event": "Identifiant invalide."
            })

        # Verify event-level president permission
        event = self.get_president_events().filter(
            pk=event_id
        ).first()

        if not event:

            raise NotFound(
                "Événement introuvable."
            )

        now = timezone.now()

        submissions = Submission.objects.filter(
            event=event
        )

        assignments = ReviewAssignment.objects.filter(
            submission__event=event
        ).exclude(
            status=ReviewAssignment.Status.CONFLICT
        )

        reviews = Review.objects.filter(
            assignment__submission__event=event,
            assignment__status=ReviewAssignment.Status.COMPLETED
        )

        # Submission statistics
        submission_stats = submissions.aggregate(

            total=Count("id"),

            submitted=Count(
                "id",
                filter=Q(
                    status=Submission.Status.SUBMITTED
                )
            ),

            under_review=Count(
                "id",
                filter=Q(
                    status=Submission.Status.UNDER_REVIEW
                )
            ),

            reviewed=Count(
                "id",
                filter=Q(
                    status=Submission.Status.REVIEWED
                )
            ),

            decided=Count(
                "id",
                filter=Q(
                    status=Submission.Status.DECIDED
                )
            ),

            accepted=Count(
                "id",
                filter=Q(
                    decision=Submission.Decision.ACCEPTED
                )
            ),

            rejected=Count(
                "id",
                filter=Q(
                    decision=Submission.Decision.REJECTED
                )
            ),

            minor_revision=Count(
                "id",
                filter=Q(
                    decision=Submission.Decision.MINOR_REVISION
                )
            )

        )

        # Assignment statistics
        assignment_stats = assignments.aggregate(

            total=Count("id"),

            assigned=Count(
                "id",
                filter=Q(
                    status=ReviewAssignment.Status.ASSIGNED
                )
            ),

            in_progress=Count(
                "id",
                filter=Q(
                    status=ReviewAssignment.Status.IN_PROGRESS
                )
            ),

            completed=Count(
                "id",
                filter=Q(
                    status=ReviewAssignment.Status.COMPLETED
                )
            ),

            overdue=Count(
                "id",
                filter=(
                    Q(deadline__lte=now)
                    & ~Q(
                        status=ReviewAssignment.Status.COMPLETED
                    )
                )
            )

        )

        # Global evaluation progress
        expected_reviews = (
            submission_stats["total"]
            * event.reviewers_per_paper
        )

        completed_reviews = assignment_stats["completed"]

        progress = (
            round(
                completed_reviews / expected_reviews * 100,
                2
            )
            if expected_reviews
            else 0
        )

        # Average score of completed reviews
        average = reviews.aggregate(
            average=Avg("global_score")
        )["average"]

        average_score = (
            str(
                average.quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP
                )
            )
            if average is not None
            else None
        )

        # Submissions grouped by scientific theme
        theme_stats = list(

            submissions.values(

                "theme_id",
                "theme__name"

            ).annotate(

                total=Count("id"),

                reviewed=Count(
                    "id",
                    filter=Q(
                        status=Submission.Status.REVIEWED
                    )
                ),

                accepted=Count(
                    "id",
                    filter=Q(
                        decision=Submission.Decision.ACCEPTED
                    )
                )

            ).order_by("theme__name")

        )

        # Reviewer workload
        reviewer_stats = list(

            assignments.values(

                "reviewer_id",
                "reviewer__user__username",
                "reviewer__affiliation__name"

            ).annotate(

                total=Count("id"),

                completed=Count(
                    "id",
                    filter=Q(
                        status=ReviewAssignment.Status.COMPLETED
                    )
                ),

                overdue=Count(
                    "id",
                    filter=(
                        Q(deadline__lte=now)
                        & ~Q(
                            status=ReviewAssignment.Status.COMPLETED
                        )
                    )
                )

            ).order_by("-total", "reviewer_id")

        )

        # Submissions ready for decision
        candidates = self.get_queryset().filter(
            event=event,
            status=Submission.Status.REVIEWED,
            decision=Submission.Decision.PENDING
        )

        ready_submissions = [

            item

            for item in CommitteeSubmissionListSerializer(
                candidates,
                many=True
            ).data

            if item["ready_for_decision"]

        ]

        response = Response({

            "event": {

                "id": event.id,

                "title": event.title,

                "status": event.status,

                "reviewers_per_paper": event.reviewers_per_paper,

                "submission_deadline": event.submission_deadline,

                "review_deadline": event.review_deadline

            },

            "submissions": submission_stats,

            "assignments": assignment_stats,

            "evaluation": {

                "expected_reviews": expected_reviews,

                "completed_reviews": completed_reviews,

                "progress": min(100, progress),

                "average_score": average_score,

                "ready_for_decision": len(ready_submissions)

            },

            "themes": theme_stats,

            "reviewer_workload": reviewer_stats,

            "ready_submissions": ready_submissions

        })

        response["Cache-Control"] = "private, no-store"

        return response

    # Relance manuelle des evaluations en attente (CO-07)
    @action(detail=True, methods=["post"])
    def remind(self, request, pk=None):

        submission = self.get_object()
        now = timezone.now()
        sent = 0

        for assignment in submission.review_assignments.filter(
            status__in=[
                ReviewAssignment.Status.ASSIGNED,
                ReviewAssignment.Status.IN_PROGRESS,
            ]
        ).select_related("reviewer__user"):
            last = assignment.last_reminder_at
            if last and (now - last).total_seconds() < 3600:
                continue
            assignment.last_reminder_at = now
            assignment.save(update_fields=["last_reminder_at"])
            Notification.objects.create(
                user=assignment.reviewer.user,
                event=submission.event,
                type=Notification.NotificationType.REMINDER,
                title="Relance d'évaluation",
                message=(
                    f"Votre évaluation de « {submission.title} » est attendue "
                    f"avant le {timezone.localtime(assignment.deadline):%d/%m/%Y}."
                ),
            )
            AuditLog.objects.create(
                actor=request.user,
                event=submission.event,
                action=AuditLog.Action.UPDATE,
                target_type="ReviewAssignment",
                target_id=str(assignment.id),
                details={"operation": "MANUAL_REMINDER"},
            )
            sent += 1

        return Response({"sent": sent})

    # ======================================
    # EXISTING AUTOMATIC ASSIGNMENT
    # ======================================

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):

        submission = self.get_object()

        assignments = assign_reviewers(
            submission_id=submission.id,
            actor=request.user
        )

        submission.refresh_from_db()

        response = Response({

            "message": "Affectation automatique réussie.",

            "submission_id": submission.id,

            "status": submission.status,

            "total_assignments": len(assignments),

            "assignments": [

                {
                    "id": assignment.id,

                    "reviewer_id": assignment.reviewer.id,

                    "reviewer_name": (
                        assignment.reviewer.user.get_full_name()
                        or assignment.reviewer.user.username
                    ),

                    "institution": (
                        assignment.reviewer.affiliation.name
                    ),

                    "status": assignment.status,

                    "deadline": assignment.deadline
                }

                for assignment in assignments

            ]

        }, status=status.HTTP_200_OK)

        response["Cache-Control"] = "private, no-store"

        return response

    
    # ======================================
    # FINAL SCIENTIFIC DECISION
    # ======================================

    @action(
        detail=True,
        methods=["post"],
        url_path="decide"
    )
    def decide(self, request, pk=None):

        # Verify object-level permission
        submission = self.get_object()

        # Prepare serializer context
        context = self.get_serializer_context()

        context["submission"] = submission

        # Validate incoming decision
        serializer = DecisionSerializer(
            data=request.data,
            context=context
        )

        serializer.is_valid(
            raise_exception=True
        )

        # Execute business logic
        submission = serializer.save()

        # Reload submission and related data
        submission = self.get_queryset().get(
            pk=submission.id
        )

        response_serializer = (
            CommitteeSubmissionDetailSerializer(
                submission,
                context=self.get_serializer_context()
            )
        )

        response = Response({

            "message": (
                "Décision scientifique enregistrée avec succès."
            ),

            "submission": response_serializer.data

        }, status=status.HTTP_200_OK)

        response["Cache-Control"] = "private, no-store"

        return response


    # Prevent caching sensitive committee responses
    def finalize_response(
        self, request, response, *args, **kwargs
    ):

        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "private, no-store"

        return response



    

class ReviewerAssignmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet
):

    permission_classes = [CanSubmitArticle]

    serializer_class = ReviewerAssignmentSerializer

    http_method_names = ["get", "post", "head", "options"]

    # Only assignments belonging to the authenticated reviewer
    def get_queryset(self):

        return ReviewAssignment.objects.filter(

            reviewer__user=self.request.user,

            reviewer__invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            ),

            reviewer__role=CommitteeMember.Role.REVIEWER,

            reviewer__event_id=F("submission__event_id")

        ).exclude(
            status=ReviewAssignment.Status.CONFLICT
        ).select_related(
            "submission",
            "submission__event",
            "submission__theme",
            "reviewer"
        ).order_by("-assigned_at")

    # ==========================================
    # GENERATE SECURE DOWNLOAD LINK
    # ==========================================

    @action(
        detail=True,
        methods=["get"],
        url_path="download-link"
    )
    def download_link(self, request, pk=None):

        assignment = self.get_object()

        if not assignment.submission.anonymous_file:
            raise NotFound("Le fichier anonyme est introuvable.")

        token = generate_download_token(
            user_id=request.user.id,
            assignment_id=assignment.id
        )

        download_url = reverse(
            "reviewer-assignment-download",
            kwargs={"pk": assignment.id},
            request=request
        )

        query = urlencode({"token": token})

        response = Response({
            "download_url": f"{download_url}?{query}",
            "expires_in": DOWNLOAD_TOKEN_MAX_AGE,
            "message": "Lien sécurisé généré avec succès."
        })

        response["Cache-Control"] = "private, no-store"

        return response

    # ==========================================
    # DOWNLOAD ANONYMOUS PDF
    # ==========================================

    @action(
        detail=True,
        methods=["get"],
        url_path="download"
    )
    def download(self, request, pk=None):

        # Recheck reviewer permissions
        assignment = self.get_object()

        token = request.query_params.get("token")

        if not token:
            raise PermissionDenied(
                "Un token de téléchargement est obligatoire."
            )

        # Verify signature, expiration and ownership
        verify_download_token(
            token=token,
            user_id=request.user.id,
            assignment_id=assignment.id
        )

        # Never use the original PDF
        pdf_file = assignment.submission.anonymous_file

        if not pdf_file:
            raise NotFound("Le fichier anonyme est introuvable.")

        # Sanitize again to protect previously uploaded PDFs
        try:

            with pdf_file.open("rb") as source:

                clean_pdf = sanitize_anonymous_pdf(source)

        except FileNotFoundError as exc:

            raise NotFound(
                "Le fichier PDF est introuvable."
            ) from exc

        clean_pdf.seek(0)

        response = FileResponse(
            clean_pdf,
            as_attachment=True,
            filename=f"anonymous-paper-{assignment.id}.pdf",
            content_type="application/pdf"
        )

        response["Cache-Control"] = "private, no-store"

        response["X-Content-Type-Options"] = "nosniff"

        response["Referrer-Policy"] = "no-referrer"

        return response


    
    @action(
        detail=True,
        methods=["get"],
        url_path="criteria"
    )
    def criteria(self, request, pk=None):

        assignment = self.get_object()

        submission = assignment.submission

        event = submission.event

        now = timezone.now()

        can_submit = bool(
            event.status == Event.Status.PUBLISHED
            and submission.status == Submission.Status.UNDER_REVIEW
            and assignment.status in [
                ReviewAssignment.Status.ASSIGNED,
                ReviewAssignment.Status.IN_PROGRESS
            ]
            and event.submission_deadline
            and now > event.submission_deadline
            and event.review_deadline
            and now < event.review_deadline
            and assignment.deadline
            and now < assignment.deadline
            and not Review.objects.filter(
                assignment=assignment
            ).exists()
        )

        return Response({

            "assignment_id": assignment.id,

            "event_title": event.title,

            "criteria": event.review_criteria,

            "minimum_score": 0,

            "maximum_score": 100,

            "deadline": assignment.deadline,

            "can_submit": can_submit

        })

    
    @action(
        detail=True,
        methods=["get", "post"],
        url_path="review"
    )
    def review(self, request, pk=None):

        assignment = self.get_object()

        # GET: Retrieve own evaluation
        if request.method == "GET":

            review = Review.objects.filter(
                assignment=assignment
            ).first()

            if not review:

                raise NotFound(
                    "Aucune évaluation soumise."
                )

            serializer = ReviewDetailSerializer(
                review
            )

            response = Response(
                serializer.data
            )

            response["Cache-Control"] = "private, no-store"

            return response

        # POST: Submit evaluation
        context = self.get_serializer_context()

        context["assignment"] = assignment

        serializer = ReviewCreateSerializer(

            data=request.data,

            context=context

        )

        serializer.is_valid(
            raise_exception=True
        )

        review = serializer.save()

        assignment.refresh_from_db()

        assignment.submission.refresh_from_db()

        response_serializer = ReviewDetailSerializer(
            review
        )

        response = Response({

            "message": "Évaluation soumise avec succès.",

            "review": response_serializer.data,

            "assignment_status": assignment.status,

            "submission_status": assignment.submission.status

        }, status=status.HTTP_201_CREATED)

        response["Cache-Control"] = "private, no-store"

        return response
    


# ==========================================
# PUBLIC CALL FOR PAPERS API
# ==========================================


    @action(
        detail=True,
        methods=["post"],
        url_path="declare-conflict"
    )
    def declare_conflict(self, request, pk=None):
        from rest_framework import serializers
        from rest_framework.response import Response
        from .services import declare_review_conflict

        assignment = self.get_object()

        reason_field = serializers.CharField(
            max_length=2000,
            allow_blank=False,
            trim_whitespace=True
        )

        reason = reason_field.run_validation(
            request.data.get("reason")
        )

        result = declare_review_conflict(
            assignment_id=assignment.id,
            actor=request.user,
            reason=reason
        )

        return Response(result)


class PublicCallForPapersViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet
):

    permission_classes = [AllowAny]

    serializer_class = PublicCallForPapersSerializer

    http_method_names = [
        "get",
        "head",
        "options"
    ]

    def get_queryset(self):

        return (
            Event.objects.filter(
                status=Event.Status.PUBLISHED
            )
            .select_related("institution")
            .prefetch_related("themes")
            .order_by("submission_deadline", "id")
        )

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs
    ):

        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs
        )

        response["Cache-Control"] = "no-store"

        return response

class SubmissionInstitutionViewSet(
    mixins.ListModelMixin,
    viewsets.GenericViewSet
):

    serializer_class = SubmissionInstitutionSerializer

    permission_classes = [
        IsAuthenticated
    ]

    http_method_names = [
        "get",
        "head",
        "options"
    ]

    pagination_class = None

    def get_queryset(self):

        return Institution.objects.all().order_by(
            "name",
            "id"
        )

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs
    ):
        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs
        )

        response["Cache-Control"] = "private, no-store"

        return response






