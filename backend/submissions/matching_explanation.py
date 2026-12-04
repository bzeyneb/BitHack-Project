import math

from core.models import AuditLog


def get_matching_explanation(assignment):
    """
    Explain a reviewer assignment using the historical
    matching scores recorded at assignment time.
    """

    audit = AuditLog.objects.filter(
        event_id=assignment.submission.event_id,
        action=AuditLog.Action.ASSIGN,
        target_type="ReviewAssignment",
        target_id=str(assignment.id)
    ).order_by("-created_at", "-id").first()

    if audit is None:
        return None

    details = audit.details

    if not isinstance(details, dict):
        return None

    # Verify that the audit belongs to this assignment.
    if details.get("submission_id") != assignment.submission_id:
        return None

    if details.get("reviewer_id") != assignment.reviewer_id:
        return None

    try:
        similarity = float(details["similarity"])
        workload = int(details["workload"])
        final_score = float(details["final_score"])

    except (KeyError, TypeError, ValueError, OverflowError):
        return None

    # Validate historical values.
    if not math.isfinite(similarity):
        return None

    if not math.isfinite(final_score):
        return None

    if not 0 <= similarity <= 100:
        return None

    if not 0 <= final_score <= 100:
        return None

    if workload < 0:
        return None

    workload_score = round(
        100 / (1 + workload),
        2
    )

    # Describe the scientific similarity.
    if similarity >= 60:
        relevance = "HIGH"
        relevance_label = "Forte correspondance scientifique"

    elif similarity >= 25:
        relevance = "MEDIUM"
        relevance_label = "Correspondance scientifique modérée"

    elif similarity > 0:
        relevance = "LOW"
        relevance_label = "Faible correspondance scientifique"

    else:
        relevance = "FALLBACK"
        relevance_label = "Attribution de secours"

    return {
        "algorithm": "TF-IDF + Cosine Similarity",

        "scientific_similarity": round(similarity, 2),

        "workload_at_assignment": workload,

        "workload_score": workload_score,

        "final_score": round(final_score, 2),

        "weights": {
            "similarity": 70,
            "workload": 30
        },

        "relevance": relevance,

        "relevance_label": relevance_label,

        "fallback_used": similarity == 0,

        "recorded_at": audit.created_at.isoformat(),

        "historical": True
    }
