
from rest_framework.permissions import BasePermission


# Permission de l'organisateur


class IsEventOrganizer(BasePermission):

    message = "Cette action est réservée aux organisateurs A2 et N4."

    def has_permission(self, request, view):

        return bool(
            request.user.is_authenticated
            and request.user.groups.filter(
                name__in=["A2", "N1", "N2", "N3", "N4"]
            ).exists()
        )

    def has_object_permission(self, request, view, obj):

        return obj.organizer_id == request.user.id



# Permission du responsable N2

class IsN2Validator(BasePermission):

    message = "Cette action est réservée aux responsables N2."

    def has_permission(self, request, view):

        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.groups.filter(name="N2").exists()
        )


# Permission du responsable N3

class IsN3Validator(BasePermission):

    message = "Cette action est réservée aux responsables N3."

    def has_permission(self, request, view):

        return bool(
            request.user and
            request.user.is_authenticated and
            request.user.groups.filter(name="N3").exists()
        )
class IsCommitteeOrganizer(IsEventOrganizer):

    def has_object_permission(self, request, view, obj):

        return (
            obj.event.organizer_id == request.user.id
        )


class IsN1Validator(BasePermission):

    message = "Cette action est réservée aux chefs de département et directeurs de laboratoire."

    def has_permission(self, request, view):
        return bool(
            request.user.is_authenticated
            and request.user.groups.filter(name__in=["N1", "N4"]).exists()
        )
