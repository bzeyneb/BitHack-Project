
from decimal import Decimal, ROUND_HALF_UP

from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotFound
)

from .models import Submission, Review, ReviewAssignment


# ==========================================
# ANONYMOUS SCIENTIFIC EVALUATION REPORT
# ==========================================

def generate_anonymous_report(
    *,
    submission_id,
    actor
):

    # 1. Authentication
    if not actor.is_authenticated or not actor.is_active:

        raise PermissionDenied(
            "Vous devez être connecté."
        )

    # 2. Verify submission ownership
    submission = Submission.objects.filter(

        pk=submission_id,

        submitted_by=actor

    ).select_related(

        "event",
        "theme"

    ).first()

    if submission is None:

        raise NotFound(
            "Communication introuvable."
        )

    # 3. Report available only after final decision
    if (
        submission.status != Submission.Status.DECIDED
        or submission.decision == Submission.Decision.PENDING
        or submission.decided_at is None
    ):

        raise ValidationError(
            "Le rapport sera disponible après "
            "la décision du comité scientifique."
        )

    # 4. Retrieve completed reviews
    reviews = list(

        Review.objects.filter(

            assignment__submission=submission,

            assignment__status=(
                ReviewAssignment.Status.COMPLETED
            )

        ).order_by("id")

    )

    required_reviews = (
        submission.event.reviewers_per_paper
    )

    # 5. Verify report consistency
    if (
        required_reviews < 1
        or len(reviews) != required_reviews
    ):

        raise ValidationError(
            "Le rapport d'évaluation est incomplet."
        )

    # 6. Build anonymous evaluations
    anonymous_reviews = []

    for index, review in enumerate(reviews, start=1):

        anonymous_reviews.append({

            "reviewer_label": (
                f"Évaluateur anonyme {index}"
            ),

            "scores": review.scores,

            "global_score": str(
                review.global_score
            ),

            "recommendation": review.recommendation,
            "recommendation_label": (
                review.get_recommendation_display()
                if review.recommendation else None
            ),
            "author_comment": review.author_comment

        })

    # 7. Calculate average score
    total_score = sum(

        (
            review.global_score
            for review in reviews
        ),

        Decimal("0")

    )

    average_score = (

        total_score / Decimal(len(reviews))

    ).quantize(

        Decimal("0.01"),

        rounding=ROUND_HALF_UP

    )

    # 8. Prepare public decision labels
    decision_messages = {

        Submission.Decision.ACCEPTED: (
            "Votre communication a été acceptée "
            "par le comité scientifique."
        ),

        Submission.Decision.REJECTED: (
            "Votre communication n'a pas été retenue "
            "par le comité scientifique."
        ),

        Submission.Decision.MINOR_REVISION: (
            "Des corrections mineures sont demandées "
            "par le comité scientifique."
        )

    }

    # 9. Return explicitly allowed information
    return {

        "report_type": "ANONYMOUS_EVALUATION_REPORT",

        "submission": {

            "id": submission.id,

            "reference": str(submission.reference),

            "title": submission.title,

            "event": submission.event.title,

            "theme": submission.theme.name,

            "version": submission.version,

            "submitted_at": submission.submitted_at

        },

        "decision": {

            "value": submission.decision,

            "label": submission.get_decision_display(),
            "accepted_format": submission.accepted_format,
            "accepted_format_label": (
                submission.get_accepted_format_display()
                if submission.accepted_format else None
            ),

            "message": decision_messages.get(
                submission.decision,
                ""
            ),

            "decided_at": submission.decided_at

        },

        "evaluation": {

            "required_reviews": required_reviews,

            "completed_reviews": len(reviews),

            "average_score": str(average_score),

            "maximum_score": 100,

            "criteria": [

                {
                    "name": criterion["name"],
                    "weight": criterion["weight"]
                }

                for criterion in submission.event.review_criteria

            ]

        },

        "reviews": anonymous_reviews,

        "confidentiality": {

            "review_type": "DOUBLE_BLIND",

            "reviewer_identity_hidden": True,

            "confidential_comments_hidden": True

        }

    }
