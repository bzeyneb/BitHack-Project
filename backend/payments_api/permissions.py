from rest_framework.permissions import BasePermission


class IsATS(BasePermission):
    """
    Restrict attendance operations to active ATS users.
    """

    message = (
        "Seuls les agents ATS autorisés peuvent "
        "effectuer le pointage."
    )

    def has_permission(self, request, view):
        user = request.user

        return (
            user.is_authenticated
            and user.is_active
            and user.groups.filter(name="A3").exists()
        )