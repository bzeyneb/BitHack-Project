from rest_framework.permissions import BasePermission

from accounts.models import Institution


# ==========================================
# 1. Permission de l'organisateur
# ==========================================

class IsEventOrganizer(BasePermission):

    message = "Cette action est réservée aux organisateurs autorisés."

    def has_permission(self, request, view):

        profile = getattr(request.user, "profile", None)
        return bool(
            profile
            and not profile.is_external
            and profile.institution_id
            and profile.institution.type in ["UNIVERSITY", "FACULTY", "DEPARTMENT", "LABORATORY"]
            and request.user
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.groups.filter(
                name__in=["A2", "N1", "N2", "N3", "N4"]
            ).exists()
        )

    def has_object_permission(self, request, view, obj):

        return obj.organizer_id == request.user.id


# ==========================================
# 2. Permission du comité scientifique
# ==========================================

class IsCommitteeOrganizer(IsEventOrganizer):

    def has_object_permission(self, request, view, obj):

        return obj.event.organizer_id == request.user.id


# ==========================================
# 3. Permission commune des validateurs
# ==========================================

class BaseValidatorPermission(BasePermission):

    required_role = None
    required_institution_type = None

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        if not user.is_active:
            return False

        if not user.groups.filter(
            name=self.required_role
        ).exists():
            return False

        profile = getattr(user, "profile", None)

        if not profile or profile.is_external or not profile.institution_id:
            return False

        return (
            profile.institution.type
            == self.required_institution_type
        )

    def has_object_permission(self, request, view, obj):

        if not self.has_permission(request, view):
            return False

        validator_institution_id = (
            request.user.profile.institution_id
        )

        institution = obj.institution

        visited = set()

        while institution is not None:

            if institution.pk in visited:
                return False

            visited.add(institution.pk)

            if institution.pk == validator_institution_id:
                return True

            institution = institution.parent

        return False


# ==========================================
# 4. Responsable N1 - Département
# ==========================================

class IsN1Validator(BaseValidatorPermission):

    message = "Cette action est réservée au responsable du département."

    required_role = "N1"

    required_institution_type = (
        Institution.InstitutionType.DEPARTMENT
    )


# ==========================================
# 5. Responsable N4 - Laboratoire
# ==========================================

class IsN4Validator(BaseValidatorPermission):

    message = "Cette action est réservée au directeur du laboratoire."

    required_role = "N4"

    required_institution_type = (
        Institution.InstitutionType.LABORATORY
    )


# ==========================================
# 6. Responsable N2 - Faculté
# ==========================================

class IsN2Validator(BaseValidatorPermission):

    message = "Cette action est réservée au responsable de la faculté."

    required_role = "N2"

    required_institution_type = (
        Institution.InstitutionType.FACULTY
    )


# ==========================================
# 7. Responsable N3 - Rectorat
# ==========================================

class IsN3Validator(BaseValidatorPermission):

    message = "Cette action est réservée au responsable du rectorat."

    required_role = "N3"

    required_institution_type = (
        Institution.InstitutionType.UNIVERSITY
    )