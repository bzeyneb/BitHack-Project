from .services import submit_review
from uuid import uuid4
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from rest_framework import serializers
from .services import decide_submission
from events.models import Event, Theme
from .pdf_security import sanitize_anonymous_pdf
from .anonymity_guard import analyze_anonymity
from .services import create_submission
from accounts.models import Institution
from .models import (
    Submission,
    SubmissionAuthor,
    ReviewAssignment,
    Review,
)
from .matching_explanation import get_matching_explanation
from .revision import can_revise


# ==========================================
# 1. SUBMISSION AUTHOR SERIALIZER
# ==========================================

class SubmissionAuthorSerializer(serializers.ModelSerializer):

    institution_name = serializers.CharField(
        source="institution.name",
        read_only=True
    )

    class Meta:
        model = SubmissionAuthor

        fields = [
            "id",
            "full_name",
            "email",
            "institution",
            "institution_name",
            "author_order",
        ]

        read_only_fields = ["id"]


# ==========================================
# 2. SUBMISSION CREATE SERIALIZER
# ==========================================

class SubmissionCreateSerializer(serializers.ModelSerializer):

    authors = SubmissionAuthorSerializer(many=True)

    class Meta:
        model = Submission

        fields = [
            "event",
            "theme",
            "title",
            "abstract",
            "keywords",
            "language",
            "preferred_format",
            "original_file",
            "anonymous_file",
            "authors",
        ]

    # Validate authors
    def validate_abstract(self, value):
        if len(value.split()) > 300:
            raise serializers.ValidationError(
                "Le resume est limite a 300 mots."
            )
        return value

    def validate_authors(self, authors):

        if not authors:
            raise serializers.ValidationError(
                "Au moins un auteur est obligatoire."
            )

        emails = set()

        for index, author in enumerate(authors, start=1):

            email = author["email"].strip().lower()

            if email in emails:
                raise serializers.ValidationError(
                    "Un auteur ne peut pas être ajouté deux fois."
                )

            emails.add(email)

            author["email"] = email
            author["author_order"] = index

        return authors

    # Validate PDF files
    def validate_pdf(self, file):

        max_size = 10 * 1024 * 1024

        if file.size > max_size:
            raise serializers.ValidationError(
                "La taille maximale du PDF est de 10 Mo."
            )

        if not file.name.lower().endswith(".pdf"):
            raise serializers.ValidationError(
                "Seuls les fichiers PDF sont autorisés."
            )

        header = file.read(5)
        file.seek(0)

        if header != b"%PDF-":
            raise serializers.ValidationError(
                "Le fichier ne semble pas être un PDF valide."
            )

        return file

    # Validate original PDF
    def validate_original_file(self, file):

        file = self.validate_pdf(file)

        # Protect the original filename
        file.name = f"{uuid4().hex}.pdf"

        return file

            # Validate anonymous PDF format
    def validate_anonymous_file(self, file):

        return self.validate_pdf(file)

    # Validate business rules
    def validate(self, attrs):

        event = attrs["event"]
        theme = attrs["theme"]
        now = timezone.now()

        # Event must be published
        if event.status != Event.Status.PUBLISHED:
            raise serializers.ValidationError({
                "event": "Cet événement n'est pas publié."
            })

        # Theme must belong to the selected event
        if theme.event_id != event.id:
            raise serializers.ValidationError({
                "theme": "Ce thème n'appartient pas à cet événement."
            })

        # Submission dates must be configured
        if not event.submission_start or not event.submission_deadline:
            raise serializers.ValidationError({
                "event": "Les dates de soumission ne sont pas configurées."
            })

        # Submission period has not started
        if now < event.submission_start:
            raise serializers.ValidationError({
                "event": "L'appel à communications n'est pas encore ouvert."
            })

        # Submission deadline has passed
        if now > event.submission_deadline:
            raise serializers.ValidationError({
                "event": "La date limite de soumission est dépassée."
            })

        # Smart Anonymity Guard
        try:
            anonymity_report = analyze_anonymity(
                original_file=attrs["original_file"],
                anonymous_file=attrs["anonymous_file"],
                authors=attrs["authors"]
            )

        except serializers.ValidationError as exc:
            raise serializers.ValidationError({
                "anonymous_file": exc.detail
            }) from exc

                 # Keep the analysis report
        self.anonymity_report = anonymity_report

        # Preliminary analysis does not create a submission
        if self.context.get("anonymity_check_only", False):
            return attrs

        # Block submissions with high anonymity risk
        if anonymity_report["risk_level"] == "HIGH":

            errors = [
                finding["message"]
                for finding in anonymity_report["findings"]
                if finding["severity"] == "HIGH"
            ]

            raise serializers.ValidationError({
                "anonymous_file": errors
            })

        # Sanitize only after anonymity verification
        attrs["anonymous_file"] = sanitize_anonymous_pdf(
            attrs["anonymous_file"]
        )

        return attrs
    # Create submission using the service layer
    def create(self, validated_data):

        return create_submission(
            user=self.context["request"].user,
            validated_data=validated_data
        )


# ==========================================
# 3. SUBMISSION DETAIL SERIALIZER
# ==========================================

class SubmissionDetailSerializer(serializers.ModelSerializer):

    authors = SubmissionAuthorSerializer(
        many=True,
        read_only=True
    )

    event_title = serializers.CharField(
        source="event.title",
        read_only=True
    )

    theme_name = serializers.CharField(
        source="theme.name",
        read_only=True
    )

    status_label = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    decision_label = serializers.CharField(
        source="get_decision_display",
        read_only=True
    )

    can_revise = serializers.SerializerMethodField()

    def get_can_revise(self, obj):
        return can_revise(obj)

    class Meta:
        model = Submission

        fields = [
            "id",
            "can_revise",
            "reference",
            "event",
            "event_title",
            "theme",
            "theme_name",
            "title",
            "abstract",
            "keywords",
            "language",
            "preferred_format",
            "accepted_format",
            "is_withdrawn",
            "withdrawal_reason",
            "authors",
            "version",
            "status",
            "status_label",
            "decision",
            "decision_label",
            "submitted_at",
            "decided_at",
        ]

        read_only_fields = fields


# ==========================================
# 4. ANONYMOUS SUBMISSION SERIALIZER
# ==========================================

class AnonymousSubmissionSerializer(serializers.ModelSerializer):

    theme_name = serializers.CharField(
        source="theme.name",
        read_only=True
    )

    class Meta:
        model = Submission

        fields = [
            "id",
            "title",
            "abstract",
            "keywords",
            "language",
            "preferred_format",
            "theme_name",
            "version"
        ]

        read_only_fields = fields


# ==========================================
# 5. REVIEWER ASSIGNMENT SERIALIZER
# ==========================================

class ReviewerAssignmentSerializer(serializers.ModelSerializer):

    submission = AnonymousSubmissionSerializer(
        read_only=True
    )

    event_title = serializers.CharField(
        source="submission.event.title",
        read_only=True
    )

    status_label = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    class Meta:
        model = ReviewAssignment

        fields = [
            "id",
            "submission",
            "event_title",
            "status",
            "status_label",
            "assigned_at",
            "deadline"
        ]

        read_only_fields = fields



    
# ==========================================
# SCIENTIFIC REVIEW SERIALIZERS
# ==========================================

class ReviewCreateSerializer(serializers.Serializer):

    recommendation = serializers.ChoiceField(
        choices=Review.Recommendation.choices,
        required=True
    )

    scores = serializers.DictField(
        allow_empty=False
    )

    author_comment = serializers.CharField(
        max_length=5000,
        allow_blank=False,
        trim_whitespace=True
    )

    confidential_comment = serializers.CharField(
        max_length=5000,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True
    )

    def validate(self, attrs):

        allowed_fields = {
            "scores",
            "recommendation",
            "author_comment",
            "confidential_comment"
        }

        unexpected_fields = (
            set(self.initial_data.keys()) - allowed_fields
        )

        if unexpected_fields:

            raise serializers.ValidationError(
                "Champs non autorisés : "
                + ", ".join(sorted(unexpected_fields))
            )

        return attrs

    def create(self, validated_data):

        return submit_review(
            assignment_id=self.context["assignment"].id,
            actor=self.context["request"].user,
            **validated_data
        )


class ReviewDetailSerializer(serializers.ModelSerializer):

    assignment_id = serializers.IntegerField(
        read_only=True
    )

    class Meta:

        model = Review

        fields = [
            "id",
            "assignment_id",
            "scores",
            "global_score",
            "recommendation",
            "author_comment",
            "confidential_comment",
            "submitted_at",
            "updated_at"
        ]

        read_only_fields = fields

# ==========================================
# COMMITTEE PRESIDENT SERIALIZERS
# ==========================================

class CommitteeReviewSerializer(serializers.ModelSerializer):

    reviewer_name = serializers.SerializerMethodField()

    reviewer_institution = serializers.CharField(
        source="assignment.reviewer.affiliation.name",
        read_only=True
    )

    class Meta:

        model = Review

        fields = [
            "id",
            "reviewer_name",
            "reviewer_institution",
            "scores",
            "global_score",
            "recommendation",
            "author_comment",
            "confidential_comment",
            "submitted_at"
        ]

        read_only_fields = fields

    def get_reviewer_name(self, obj):

        user = obj.assignment.reviewer.user

        return user.get_full_name() or user.username


class CommitteeAssignmentSerializer(serializers.ModelSerializer):

    reviewer_name = serializers.SerializerMethodField()

    matching_explanation = serializers.SerializerMethodField()

    institution = serializers.CharField(
        source="reviewer.affiliation.name",
        read_only=True
    )

    status_label = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    is_overdue = serializers.SerializerMethodField()

    review = CommitteeReviewSerializer(
        read_only=True
    )

    class Meta:

        model = ReviewAssignment

        fields = [
            "id",
            "reviewer_name",
            "institution",
            "status",
            "status_label",
            "assigned_at",
            "deadline",
            "is_overdue",
            "conflict_reason",
            "conflict_declared_at",
            "review",
            "matching_explanation"
        ]

        read_only_fields = fields

    def get_reviewer_name(self, obj):

        user = obj.reviewer.user

        return user.get_full_name() or user.username

    def get_is_overdue(self, obj):

        return bool(
            obj.deadline
            and timezone.now() >= obj.deadline
            and obj.status in [
                ReviewAssignment.Status.ASSIGNED,
                ReviewAssignment.Status.IN_PROGRESS
            ]
        )

    def get_matching_explanation(self, obj):

        return get_matching_explanation(obj)


class CommitteeSubmissionListSerializer(serializers.ModelSerializer):

    event_title = serializers.CharField(
        source="event.title",
        read_only=True
    )

    theme_name = serializers.CharField(
        source="theme.name",
        read_only=True
    )

    status_label = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    decision_label = serializers.CharField(
        source="get_decision_display",
        read_only=True
    )

    required_reviews = serializers.IntegerField(
        source="event.reviewers_per_paper",
        read_only=True
    )

    total_assignments = serializers.SerializerMethodField()

    completed_reviews = serializers.SerializerMethodField()

    progress = serializers.SerializerMethodField()

    average_score = serializers.SerializerMethodField()

    ready_for_decision = serializers.SerializerMethodField()

    divergence_detected = serializers.SerializerMethodField()
    score_gap = serializers.SerializerMethodField()
    recommendations_complete = serializers.SerializerMethodField()

    class Meta:

        model = Submission

        fields = [
            "id",
            "reference",
            "event",
            "event_title",
            "theme",
            "theme_name",
            "title",
            "language",
            "preferred_format",
            "accepted_format",
            "is_withdrawn",
            "status",
            "status_label",
            "decision",
            "decision_label",
            "required_reviews",
            "total_assignments",
            "completed_reviews",
            "progress",
            "average_score",
            "divergence_detected",
            "score_gap",
            "recommendations_complete",
            "ready_for_decision",
            "submitted_at"
        ]

        read_only_fields = fields

    def get_total_assignments(self, obj):

        return sum(
            1
            for assignment in obj.review_assignments.all()
            if assignment.status != ReviewAssignment.Status.CONFLICT
        )

    def get_completed_reviews(self, obj):

        return sum(
            1
            for assignment in obj.review_assignments.all()
            if assignment.status == ReviewAssignment.Status.COMPLETED
        )

    def get_progress(self, obj):

        required = obj.event.reviewers_per_paper

        if not required:

            return 0

        completed = self.get_completed_reviews(obj)

        return min(
            100,
            round(completed / required * 100, 2)
        )

    def _valid_reviews(self, obj):
        return [
            assignment.review
            for assignment in obj.review_assignments.all()
            if assignment.status == ReviewAssignment.Status.COMPLETED
            and hasattr(assignment, "review")
        ]

    def get_divergence_detected(self, obj):
        recommendations = {
            review.recommendation
            for review in self._valid_reviews(obj)
            if review.recommendation
        }
        return len(recommendations) > 1

    def get_score_gap(self, obj):
        scores = [
            float(review.global_score)
            for review in self._valid_reviews(obj)
        ]

        if len(scores) < 2:
            return None

        return round(max(scores) - min(scores), 2)

    def get_recommendations_complete(self, obj):
        reviews = self._valid_reviews(obj)

        return (
            len(reviews) == obj.event.reviewers_per_paper
            and all(review.recommendation for review in reviews)
        )

    def get_average_score(self, obj):

        scores = []

        for assignment in obj.review_assignments.all():

            if assignment.status != ReviewAssignment.Status.COMPLETED:

                continue

            review = getattr(assignment, "review", None)

            if review is not None:

                scores.append(review.global_score)

        if not scores:

            return None

        average = sum(
            scores,
            Decimal("0")
        ) / Decimal(len(scores))

        return str(
            average.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )
        )

    def get_ready_for_decision(self, obj):

        required = obj.event.reviewers_per_paper

        assignments = [
            assignment
            for assignment in obj.review_assignments.all()
            if assignment.status != ReviewAssignment.Status.CONFLICT
        ]

        return bool(
            obj.status == Submission.Status.REVIEWED
            and obj.decision == Submission.Decision.PENDING
            and required > 0
            and len(assignments) == required
            and all(
                assignment.status == ReviewAssignment.Status.COMPLETED
                and getattr(assignment, "review", None) is not None
                for assignment in assignments
            )
        )


class CommitteeSubmissionDetailSerializer(
    CommitteeSubmissionListSerializer
):

    authors = SubmissionAuthorSerializer(
        many=True,
        read_only=True
    )

    assignments = CommitteeAssignmentSerializer(
        source="review_assignments",
        many=True,
        read_only=True
    )

    class Meta(CommitteeSubmissionListSerializer.Meta):

        fields = CommitteeSubmissionListSerializer.Meta.fields + [
            "abstract",
            "keywords",
            "authors",
            "version",
            "assignments",
            "decided_at"
        ]

        read_only_fields = fields


# ==========================================
# FINAL DECISION SERIALIZER
# ==========================================

class DecisionSerializer(serializers.Serializer):

    decision = serializers.ChoiceField(
        choices=[
            Submission.Decision.ACCEPTED,
            Submission.Decision.REJECTED,
            Submission.Decision.MINOR_REVISION
        ]
    )

    accepted_format = serializers.ChoiceField(
        choices=Submission.PresentationFormat.choices,
        required=False
    )

    # RG-13 : toute decision porte un motif
    reason = serializers.CharField(
        max_length=1000,
        error_messages={
            "required": "Le motif de la décision est obligatoire.",
            "blank": "Le motif de la décision est obligatoire.",
        },
    )

    def validate(self, attrs):

        allowed_fields = {"decision", "accepted_format", "reason"}

        unexpected_fields = (
            set(self.initial_data.keys()) - allowed_fields
        )

        if unexpected_fields:

            raise serializers.ValidationError(
                "Champs non autorisés : "
                + ", ".join(sorted(unexpected_fields))
            )

        if attrs["decision"] == Submission.Decision.ACCEPTED:
            if not attrs.get("accepted_format"):
                raise serializers.ValidationError({
                    "accepted_format": "Choisissez Oral ou Poster."
                })
        elif "accepted_format" in attrs:
            raise serializers.ValidationError({
                "accepted_format": "Format non applicable."
            })

        return attrs

    def create(self, validated_data):

        return decide_submission(
            submission_id=self.context["submission"].id,
            actor=self.context["request"].user,
            decision=validated_data["decision"],
            accepted_format=validated_data.get("accepted_format"),
            reason=validated_data["reason"]
        )

    
# ==========================================
# PUBLIC CALL FOR PAPERS SERIALIZERS
# ==========================================

class PublicThemeSerializer(serializers.ModelSerializer):

    class Meta:

        model = Theme

        fields = [
            "id",
            "name",
            "description"
        ]

        read_only_fields = fields


class PublicCallForPapersSerializer(
    serializers.ModelSerializer
):

    themes = PublicThemeSerializer(
        many=True,
        read_only=True
    )

    institution_name = serializers.CharField(
        source="institution.name",
        read_only=True
    )

    event_type_label = serializers.CharField(
        source="get_event_type_display",
        read_only=True
    )

    call_status = serializers.SerializerMethodField()

    is_submission_open = serializers.SerializerMethodField()

    submission_format = serializers.SerializerMethodField()

    class Meta:

        model = Event

        fields = [
            "id",
            "slug",
            "title",
            "event_type",
            "event_type_label",
            "institution_name",
            "description",
            "objectives",
            "location",
            "start_date",
            "end_date",
            "submission_start",
            "submission_deadline",
            "review_deadline",
            "notification_date",
            "submission_instructions",
            "reviewers_per_paper",
            "themes",
            "call_status",
            "is_submission_open",
            "submission_format"
        ]

        read_only_fields = fields

    def get_call_status(self, obj):

        now = timezone.now()

        if obj.status != Event.Status.PUBLISHED:

            return "UNAVAILABLE"

        if (
            not obj.submission_start
            or not obj.submission_deadline
        ):

            return "NOT_CONFIGURED"

        if now < obj.submission_start:

            return "UPCOMING"

        if now > obj.submission_deadline:

            return "CLOSED"

        return "OPEN"

    def get_is_submission_open(self, obj):

        return self.get_call_status(obj) == "OPEN"

    def get_submission_format(self, obj):

        return {
            "file_type": "PDF",
            "maximum_file_size_mb": 10,
            "original_pdf_required": True,
            "anonymous_pdf_required": True,
            "anonymous_pdf_maximum_pages": 100,
            "review_type": "DOUBLE_BLIND",
            "accepted_languages": ["FR", "EN", "AR"],
            "accepted_formats": ["ORAL", "POSTER"],
            "maximum_abstract_words": 300,
            "maximum_principal_author_submissions": 3
        }

class SubmissionInstitutionSerializer(serializers.ModelSerializer):

    institution_type = serializers.CharField(
        source="type",
        read_only=True
    )

    class Meta:
        model = Institution

        fields = [
            "id",
            "name",
            "institution_type",
            "country",
        ]

        read_only_fields = fields
