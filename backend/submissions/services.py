from django.db.models import Count, Q
from rest_framework.exceptions import PermissionDenied, NotFound
from .models import Review
from .evaluation import calculate_weighted_score, parse_decimal
from events.models import CommitteeMember
from accounts.models import Institution
from .models import ReviewAssignment
from .matching import calculate_similarity
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
    NotFound
)

from events.models import Event
from core.models import Notification, AuditLog

from .models import Submission, SubmissionAuthor


# ==========================================
# 1. CREATE SCIENTIFIC SUBMISSION
# ==========================================

@transaction.atomic
def create_submission(*, user, validated_data):

    # Copy validated data
    data = validated_data.copy()

    # Extract authors
    authors_data = data.pop("authors")

    # Lock and reload the event
    event = Event.objects.select_for_update().get(
        pk=data["event"].pk
    )

    now = timezone.now()

    # Recheck submission conditions
    if (
        event.status != Event.Status.PUBLISHED
        or not event.submission_start
        or not event.submission_deadline
        or not (
            event.submission_start
            <= now
            <= event.submission_deadline
        )
    ):
        raise ValidationError(
            "L'appel à communications est fermé."
        )

    if data["theme"].event_id != event.id:
        raise ValidationError(
            "Le thème ne correspond pas à cet événement."
        )

    # RG-05: maximum 300 words
    if len(data["abstract"].split()) > 300:
        raise ValidationError({
            "abstract": "Le resume est limite a 300 mots."
        })

    # RG-05: maximum 3 submissions per principal author
    if not authors_data:
        raise ValidationError({
            "authors": "Au moins un auteur est obligatoire."
        })

    principal_email = authors_data[0]["email"].strip().lower()

    principal_count = SubmissionAuthor.objects.filter(
        submission__event=event,
        author_order=1,
        email__iexact=principal_email
    ).count()

    if principal_count >= 3:
        raise ValidationError({
            "authors": "Maximum 3 communications par auteur principal."
        })

    data["event"] = event

    # Create submission
    submission = Submission.objects.create(
        submitted_by=user,
        status=Submission.Status.SUBMITTED,
        **data
    )

    # Create all authors
    SubmissionAuthor.objects.bulk_create([
        SubmissionAuthor(
            submission=submission,
            **author_data
        )
        for author_data in authors_data
    ])

    # Create confirmation notification
    Notification.objects.create(
        user=user,
        event=submission.event,
        type=Notification.NotificationType.SUBMISSION,
        title="Soumission reçue",
        message=(
            f"Votre communication « {submission.title} » "
            f"a été enregistrée avec succès. "
            f"Référence : {submission.reference}"
        )
    )

    if event.organizer_id != user.id:
        Notification.objects.create(
            user=event.organizer,
            event=event,
            type=Notification.NotificationType.SUBMISSION,
            title="Nouvelle communication recue",
            message=(
                f"Communication : {submission.title}. "
                f"Reference : {submission.reference}."
            )
        )

    # Create audit log
    AuditLog.objects.create(
        actor=user,
        event=submission.event,
        action=AuditLog.Action.SUBMIT,
        target_type="Submission",
        target_id=str(submission.id),
        details={
            "reference": str(submission.reference),
            "authors_count": len(authors_data),
            "status": submission.status
        }
    )

    

    return submission


def institution_family(institution):
    """
    Return the institution and its parent institutions.
    """
    ids = set()
    current = institution

    while current and current.id not in ids:
        ids.add(current.id)
        current = current.parent

    return ids


def get_eligible_reviewers(submission):
    """
    Exclude reviewers with conflicts of interest.
    """

    authors = list(
        submission.authors.select_related("institution")
    )

    author_institution_ids = set()

    for author in authors:
        author_institution_ids.update(
            institution_family(author.institution)
        )

    author_emails = {
        author.email.strip().lower()
        for author in authors
    }

    candidates = CommitteeMember.objects.filter(
        event=submission.event,
        role=CommitteeMember.Role.REVIEWER,
        invitation_status=(
            CommitteeMember.InvitationStatus.ACCEPTED
        ),
        user__is_active=True
    ).exclude(
        user_id=submission.submitted_by_id
    ).exclude(
        review_assignments__submission=submission
    ).select_related(
        "user",
        "affiliation"
    ).annotate(
        workload=Count(
            "review_assignments",
            filter=Q(
                review_assignments__status__in=[
                    ReviewAssignment.Status.ASSIGNED,
                    ReviewAssignment.Status.IN_PROGRESS
                ]
            ),
            distinct=True
        )
    )

    eligible = []

    for reviewer in candidates:

        reviewer_institutions = institution_family(
            reviewer.affiliation
        )

        # Conflict of affiliation
        if reviewer_institutions & author_institution_ids:
            continue

        # Conflict with a co-author
        if reviewer.user.email.strip().lower() in author_emails:
            continue

        eligible.append(reviewer)

    return eligible



def rank_reviewers(submission):
    """
    Rank eligible reviewers using scientific relevance
    and workload balancing.
    """

    reviewers = get_eligible_reviewers(submission)

    results = calculate_similarity(
        submission,
        reviewers
    )

    for item in results:

        workload = item["reviewer"].workload
        similarity = item["similarity"]

        workload_score = 100 / (1 + workload)

        final_score = (
            0.70 * similarity
            + 0.30 * workload_score
        )

        item["workload"] = workload
        item["workload_score"] = round(workload_score, 2)
        item["final_score"] = round(final_score, 2)

    results.sort(
        key=lambda item: (
            item["similarity"] <= 0,
            -item["final_score"],
            item["reviewer"].id
        )
    )

    return results


   
@transaction.atomic
def assign_reviewers(*, submission_id, actor):

    # 1. Lock event and submission
    event_id = Submission.objects.values_list(
        "event_id", flat=True
    ).get(pk=submission_id)

    event = Event.objects.select_for_update().get(
        pk=event_id
    )

    submission = Submission.objects.select_for_update().get(
        pk=submission_id,
        event=event
    )

    # 2. Verify president permission
    is_president = CommitteeMember.objects.filter(
        event=event,
        user=actor,
        role=CommitteeMember.Role.PRESIDENT,
        invitation_status=(
            CommitteeMember.InvitationStatus.ACCEPTED
        ),
        user__is_active=True
    ).exists()

    if not is_president:
        raise ValidationError(
            "Seul le président du comité peut lancer "
            "cette affectation."
        )

    # 3. Check deadlines
    now = timezone.now()

    if event.status != Event.Status.PUBLISHED:
        raise ValidationError(
            "Cet événement n'est pas publié."
        )

    if not event.submission_deadline:
        raise ValidationError(
            "Date limite de soumission non configurée."
        )

    if now <= event.submission_deadline:
        raise ValidationError(
            "L'appel à communications est encore ouvert."
        )

    if not event.review_deadline or now >= event.review_deadline:
        raise ValidationError(
            "La période d'évaluation est fermée "
            "ou non configurée."
        )

    # 4. Prevent duplicate assignments
    existing = list(
        ReviewAssignment.objects.filter(
            submission=submission
        ).exclude(
            status=ReviewAssignment.Status.CONFLICT
        )
    )

    required = event.reviewers_per_paper

    if len(existing) == required:
        return existing

    if submission.status not in [
        Submission.Status.SUBMITTED,
        Submission.Status.UNDER_REVIEW
    ]:
        raise ValidationError(
            "Cette soumission ne peut pas être affectée."
        )

    remaining = required - len(existing)

    if remaining <= 0:
        raise ValidationError(
            "Nombre d'affectations incohérent."
        )

    
    # 5. Smart Reviewer Matching
    ranked = rank_reviewers(submission)

    # Security eligibility remains mandatory.
    # Positive similarity reviewers are ranked first.
    # Zero-similarity reviewers remain available as fallback.

    if len(ranked) < remaining:
        raise ValidationError(
            "Nombre insuffisant de reviewers éligibles. "
            "Le président doit compléter le comité."
        )

    selected = ranked[:remaining]


    assignments = list(existing)

    # 6. Save assignments
    for item in selected:

        reviewer = item["reviewer"]

        assignment = ReviewAssignment.objects.create(
            submission=submission,
            reviewer=reviewer,
            status=ReviewAssignment.Status.ASSIGNED,
            deadline=min(
                event.review_deadline,
                now + timedelta(days=15)
            )
        )

        assignments.append(assignment)

        # 7. Notify reviewer without revealing authors
        Notification.objects.create(
            user=reviewer.user,
            event=event,
            type=Notification.NotificationType.REVIEW,
            title="Nouvelle communication à évaluer",
            message=(
                "Une communication scientifique vous "
                "a été assignée. Consultez votre espace "
                "d'évaluation."
            )
        )

        # 8. Record audit information
        AuditLog.objects.create(
            actor=actor,
            event=event,
            action=AuditLog.Action.ASSIGN,
            target_type="ReviewAssignment",
            target_id=str(assignment.id),
            details={
                "submission_id": submission.id,
                "reviewer_id": reviewer.id,
                "similarity": item["similarity"],
                "workload": item["workload"],
                "final_score": item["final_score"]
            }
        )

    # 9. Update submission status
    submission.status = Submission.Status.UNDER_REVIEW

    submission.save(
        update_fields=["status", "updated_at"]
    )

    return assignments


# ==========================================
# SUBMIT SCIENTIFIC REVIEW
# ==========================================

@transaction.atomic
def submit_review(
    *,
    assignment_id,
    actor,
    scores,
    author_comment,
    confidential_comment="",
    recommendation=None
):

    # 1. Verify authenticated and active user
    if not actor.is_authenticated or not actor.is_active:

        raise PermissionDenied(
            "Vous devez être connecté."
        )

    # 2. Find assignment
    assignment_info = ReviewAssignment.objects.filter(
        pk=assignment_id,
        reviewer__user=actor
    ).values(
        "submission_id",
        "submission__event_id"
    ).first()

    if not assignment_info:

        raise NotFound(
            "Affectation introuvable."
        )

    # 3. Lock database records
    event = Event.objects.select_for_update().get(
        pk=assignment_info["submission__event_id"]
    )

    submission = Submission.objects.select_for_update().get(
        pk=assignment_info["submission_id"],
        event=event
    )

    assignment = ReviewAssignment.objects.select_for_update().get(
        pk=assignment_id,
        submission=submission
    )

    # 4. Verify reviewer permissions
    reviewer = assignment.reviewer

    if (
        reviewer.user_id != actor.id
        or reviewer.event_id != event.id
        or reviewer.role != CommitteeMember.Role.REVIEWER
        or reviewer.invitation_status != (
            CommitteeMember.InvitationStatus.ACCEPTED
        )
    ):

        raise PermissionDenied(
            "Vous n'êtes pas autorisé à évaluer cette communication."
        )

    # 5. Verify event status
    if event.status != Event.Status.PUBLISHED:

        raise ValidationError(
            "Cet événement n'est pas ouvert aux évaluations."
        )

    # 6. Prevent duplicate reviews
    if (
        assignment.status == ReviewAssignment.Status.COMPLETED
        or Review.objects.filter(
            assignment=assignment
        ).exists()
    ):

        raise ValidationError(
            "Cette évaluation a déjà été soumise."
        )

    # 7. Verify submission status
    if submission.status != Submission.Status.UNDER_REVIEW:

        raise ValidationError(
            "Cette communication n'est pas en cours d'évaluation."
        )

    if assignment.status not in [
        ReviewAssignment.Status.ASSIGNED,
        ReviewAssignment.Status.IN_PROGRESS
    ]:

        raise ValidationError(
            "Cette affectation ne peut pas être évaluée."
        )

    # 8. Verify evaluation period
    now = timezone.now()

    if (
        not event.submission_deadline
        or now <= event.submission_deadline
    ):

        raise ValidationError(
            "La période d'évaluation n'a pas encore commencé."
        )

    if (
        not event.review_deadline
        or now >= event.review_deadline
        or not assignment.deadline
        or now >= assignment.deadline
    ):

        raise ValidationError(
            "La date limite d'évaluation est dépassée."
        )

    # 9. Validate comments
    if (
        not isinstance(author_comment, str)
        or not author_comment.strip()
    ):

        raise ValidationError({
            "author_comment":
                "Le commentaire destiné aux auteurs est obligatoire."
        })

    if not isinstance(confidential_comment, str):

        raise ValidationError({
            "confidential_comment":
                "Le commentaire confidentiel est invalide."
        })

    author_comment = author_comment.strip()
    confidential_comment = confidential_comment.strip()

    if (
        len(author_comment) > 5000
        or len(confidential_comment) > 5000
    ):

        raise ValidationError(
            "Les commentaires ne doivent pas dépasser 5000 caractères."
        )

    # 10. Calculate global score on the server
    global_score = calculate_weighted_score(
        criteria=event.review_criteria,
        scores=scores
    )

    # Normalize scores for JSONField storage
    normalized_scores = {
        name: str(parse_decimal(value, name))
        for name, value in scores.items()
    }

    # 11. Save review
    if (
        recommendation is not None
        and recommendation not in Review.Recommendation.values
    ):
        raise ValidationError({
            "recommendation": "Recommandation invalide."
        })

    review = Review.objects.create(
        recommendation=recommendation,

        assignment=assignment,

        scores=normalized_scores,

        global_score=global_score,

        author_comment=author_comment,

        confidential_comment=confidential_comment

    )

    # 12. Complete assignment
    assignment.status = ReviewAssignment.Status.COMPLETED

    assignment.save(
        update_fields=["status"]
    )

    # 13. Check evaluation progress
    total_assignments = ReviewAssignment.objects.filter(
        submission=submission
    ).exclude(
        status=ReviewAssignment.Status.CONFLICT
    ).count()

    completed_assignments = ReviewAssignment.objects.filter(
        submission=submission,
        status=ReviewAssignment.Status.COMPLETED
    ).count()

    # 14. Complete submission evaluation
    if (
        total_assignments == event.reviewers_per_paper
        and completed_assignments == total_assignments
    ):

        submission.status = Submission.Status.REVIEWED

        submission.save(
            update_fields=["status", "updated_at"]
        )

        # Notify committee president
        president = CommitteeMember.objects.filter(

            event=event,

            role=CommitteeMember.Role.PRESIDENT,

            invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            ),

            user__is_active=True

        ).first()

        if president:

            Notification.objects.create(

                user=president.user,

                event=event,

                type=Notification.NotificationType.REVIEW,

                title="Évaluations terminées",

                message=(
                    f"Toutes les évaluations de la communication "
                    f"« {submission.title} » sont terminées. "
                    f"Vous pouvez maintenant prendre une décision."
                )

            )

    # 15. Create audit log
    AuditLog.objects.create(

        actor=actor,

        event=event,

        action=AuditLog.Action.REVIEW,

        target_type="Review",

        target_id=str(review.id),

        details={

            "submission_id": submission.id,

            "assignment_id": assignment.id,

            "global_score": str(global_score),
            "recommendation": review.recommendation,

            "completed_assignments": completed_assignments,

            "total_assignments": total_assignments,

            "submission_status": submission.status

        }

    )

    return review


# ==========================================
# FINAL SCIENTIFIC DECISION SERVICE
# ==========================================

@transaction.atomic
def decide_submission(
    *,
    submission_id,
    actor,
    decision,
    accepted_format=None,
    reason=""
):

    # 1. Authentication
    if not actor.is_authenticated or not actor.is_active:

        raise PermissionDenied(
            "Vous devez être connecté."
        )

    # 2. Validate decision
    allowed_decisions = [
        Submission.Decision.ACCEPTED,
        Submission.Decision.REJECTED,
        Submission.Decision.MINOR_REVISION
    ]

    if decision not in allowed_decisions:

        raise ValidationError({
            "decision": "Décision invalide."
        })

    # 3. Find submission
    submission_info = Submission.objects.filter(
        pk=submission_id
    ).values(
        "event_id"
    ).first()

    if not submission_info:

        raise NotFound(
            "Communication introuvable."
        )

    # 4. Lock event and submission
    event = Event.objects.select_for_update().get(
        pk=submission_info["event_id"]
    )

    submission = Submission.objects.select_for_update().get(
        pk=submission_id,
        event=event
    )

    # 5. Verify committee president
    is_president = CommitteeMember.objects.filter(

        event=event,

        user=actor,

        role=CommitteeMember.Role.PRESIDENT,

        invitation_status=(
            CommitteeMember.InvitationStatus.ACCEPTED
        ),

        user__is_active=True

    ).exists()

    if not is_president:

        raise NotFound(
            "Communication introuvable."
        )

    # 6. Verify event status
    if event.status != Event.Status.PUBLISHED:

        raise ValidationError(
            "Cet événement n'est pas ouvert aux décisions."
        )

    # 7. Prevent duplicate or modified decisions
    if (
        submission.status == Submission.Status.DECIDED
        or submission.decision != Submission.Decision.PENDING
    ):

        raise ValidationError(
            "Une décision a déjà été enregistrée."
        )

    # 8. Verify submission status
    if submission.status != Submission.Status.REVIEWED:

        raise ValidationError(
            "Toutes les évaluations doivent être terminées."
        )

    # 9. Verify required assignments
    assignments = list(

        ReviewAssignment.objects.filter(
            submission=submission
        ).exclude(
            status=ReviewAssignment.Status.CONFLICT
        ).select_related(
            "review"
        )

    )

    required_reviews = event.reviewers_per_paper

    if (
        required_reviews < 1
        or len(assignments) != required_reviews
    ):

        raise ValidationError(
            "Le nombre d'évaluations est insuffisant "
            "ou incohérent."
        )

    # 10. Verify every review
    for assignment in assignments:

        if (
            assignment.status
            != ReviewAssignment.Status.COMPLETED
        ):

            raise ValidationError(
                "Certaines évaluations ne sont pas terminées."
            )

        if getattr(assignment, "review", None) is None:

            raise ValidationError(
                "Une évaluation est manquante."
            )

    # 11. Save final decision
    previous_status = submission.status

    if decision == Submission.Decision.ACCEPTED:
        if accepted_format is None:
            accepted_format = submission.preferred_format

        if accepted_format not in Submission.PresentationFormat.values:
            raise ValidationError({
                "accepted_format": "Format invalide."
            })
    elif accepted_format is not None:
        raise ValidationError({
            "accepted_format": "Format reserve aux communications acceptees."
        })

    submission.accepted_format = accepted_format
    submission.decision = decision

    submission.status = Submission.Status.DECIDED

    submission.decided_by = actor

    submission.decided_at = timezone.now()

    submission.save(
        update_fields=[
            "decision",
            "accepted_format",
            "status",
            "decided_by",
            "decided_at",
            "updated_at"
        ]
    )

    # 12. Prepare anonymous notification
    messages = {

        Submission.Decision.ACCEPTED: (
            "Communication acceptée",
            "Votre communication scientifique a été acceptée "
            "par le comité scientifique."
        ),

        Submission.Decision.REJECTED: (
            "Communication refusée",
            "Votre communication scientifique n'a pas été "
            "retenue par le comité scientifique."
        ),

        Submission.Decision.MINOR_REVISION: (
            "Révision mineure demandée",
            "Le comité scientifique demande des corrections "
            "mineures concernant votre communication."
        )

    }

    notification_title, notification_message = messages[decision]

    # 13. Notify submission owner
    Notification.objects.create(

        user=submission.submitted_by,

        event=event,

        type=Notification.NotificationType.DECISION,

        title=notification_title,

        message=(
            f"{notification_message} "
            + (
                f"Format retenu : {accepted_format}. "
                if accepted_format else ""
            )
            + " "
            f"Communication : {submission.title}. "
            f"Référence : {submission.reference}."
        )

    )

    # 14. Create audit log
    AuditLog.objects.create(

        actor=actor,

        event=event,

        action=AuditLog.Action.DECIDE,

        target_type="Submission",

        target_id=str(submission.id),

        details={

            "reference": str(submission.reference),

            "previous_status": previous_status,

            "new_status": submission.status,

            "decision": submission.decision,
            "accepted_format": submission.accepted_format,
            "reason": reason,

            "completed_reviews": len(assignments),

            "decided_at": submission.decided_at.isoformat()

        }

    )

    return submission






# ==========================================
# V2 - DECLARE REVIEW CONFLICT
# ==========================================

@transaction.atomic
def declare_review_conflict(*, assignment_id, actor, reason):

    if not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied("Authentification obligatoire.")

    reason = reason.strip()

    if not reason or len(reason) > 2000:
        raise ValidationError({
            "reason": "Un motif valide est obligatoire (2000 caracteres maximum)."
        })

    info = ReviewAssignment.objects.filter(
        pk=assignment_id,
        reviewer__user=actor
    ).values(
        "submission_id",
        "submission__event_id"
    ).first()

    if not info:
        raise NotFound("Affectation introuvable.")

    event = Event.objects.select_for_update().get(
        pk=info["submission__event_id"]
    )

    submission = Submission.objects.select_for_update().get(
        pk=info["submission_id"]
    )

    assignment = ReviewAssignment.objects.select_for_update().get(
        pk=assignment_id,
        submission=submission
    )

    reviewer = assignment.reviewer

    if (
        reviewer.user_id != actor.id
        or reviewer.event_id != event.id
        or reviewer.role != CommitteeMember.Role.REVIEWER
        or reviewer.invitation_status != CommitteeMember.InvitationStatus.ACCEPTED
    ):
        raise PermissionDenied("Action non autorisee.")

    if (
        event.status != Event.Status.PUBLISHED
        or submission.status != Submission.Status.UNDER_REVIEW
        or assignment.status not in [
            ReviewAssignment.Status.ASSIGNED,
            ReviewAssignment.Status.IN_PROGRESS
        ]
    ):
        raise ValidationError(
            "Cette affectation ne permet plus de declarer un conflit."
        )

    if Review.objects.filter(assignment=assignment).exists():
        raise ValidationError("Une evaluation existe deja.")

    assignment.status = ReviewAssignment.Status.CONFLICT
    assignment.conflict_reason = reason
    assignment.conflict_declared_at = timezone.now()

    assignment.save(update_fields=[
        "status",
        "conflict_reason",
        "conflict_declared_at"
    ])

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.UPDATE,
        target_type="ReviewAssignment",
        target_id=str(assignment.id),
        details={
            "operation": "DECLARE_CONFLICT",
            "submission_id": submission.id,
            "reason": reason
        }
    )

    president = CommitteeMember.objects.filter(
        event=event,
        role=CommitteeMember.Role.PRESIDENT,
        invitation_status=CommitteeMember.InvitationStatus.ACCEPTED,
        user__is_active=True
    ).first()

    replaced = False
    replacement_error = None

    if president:
        try:
            assignments = assign_reviewers(
                submission_id=submission.id,
                actor=president.user
            )
            replaced = len(assignments) == event.reviewers_per_paper

        except ValidationError as exc:
            replacement_error = str(exc.detail)

        Notification.objects.create(
            user=president.user,
            event=event,
            type=Notification.NotificationType.REVIEW,
            title="Conflit d'interet declare",
            message=(
                f"Communication : {submission.title}. "
                + (
                    "Remplacement automatique effectue."
                    if replaced else
                    "Remplacement en attente. Intervention requise."
                )
            )
        )

    return {
        "assignment_id": assignment.id,
        "status": assignment.status,
        "replacement_success": replaced,
        "replacement_error": replacement_error
    }
