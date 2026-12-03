
from rest_framework.permissions import BasePermission

from events.models import CommitteeMember
from .models import ReviewAssignment


# ==========================================
# 1. AUTHENTICATED USER
# ==========================================

class CanSubmitArticle(BasePermission):

    message = "Vous devez être connecté pour soumettre un article."

    def has_permission(self, request, view):

        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
        )


# ==========================================
# 2. SUBMISSION OWNER
# ==========================================

class IsSubmissionOwner(CanSubmitArticle):

    message = "Vous ne pouvez accéder qu'à vos propres soumissions."

    def has_object_permission(self, request, view, obj):

        return obj.submitted_by_id == request.user.id


# ==========================================
# 3. ASSIGNED REVIEWER
# ==========================================

class IsAssignedReviewer(CanSubmitArticle):

    message = "Cet article ne vous est pas assigné."

    def has_object_permission(self, request, view, obj):

        return ReviewAssignment.objects.filter(
            submission=obj,
            reviewer__user=request.user,
            reviewer__event_id=obj.event_id,
            reviewer__invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        ).exists()


# ==========================================
# 4. COMMITTEE PRESIDENT
# ==========================================

class IsCommitteePresident(CanSubmitArticle):

    message = "Cette action est réservée au président du comité."

    def has_object_permission(self, request, view, obj):

        return CommitteeMember.objects.filter(
            event_id=obj.event_id,
            user=request.user,
            role=CommitteeMember.Role.PRESIDENT,
            invitation_status=(
                CommitteeMember.InvitationStatus.ACCEPTED
            )
        ).exists()
