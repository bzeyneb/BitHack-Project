import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import (
    csrf_protect,
    ensure_csrf_cookie
)
from django.views.decorators.http import require_GET, require_POST


# ==========================================
# VÉRIFIER LES DROITS D'ACCÈS
# ==========================================

def has_m1_access(user):

    if not user.is_authenticated or not user.is_active:
        return False

    allowed_roles = ["A2", "N1", "N2", "N3", "N4"]

    has_role = user.groups.filter(
        name__in=allowed_roles
    ).exists()

    has_invitation = user.committee_memberships.exists()

    return has_role or has_invitation


# ==========================================
# INFORMATIONS UTILISATEUR
# ==========================================

def get_user_data(user):

    roles = list(
        user.groups.values_list("name", flat=True)
    )

    profile = getattr(user, "profile", None)

    institution = (
        profile.institution if profile else None
    )

    return {
        "id": user.id,

        "username": user.username,

        "full_name": (
            user.get_full_name() or user.username
        ),

        "roles": roles,

        "has_committee_access": (
            user.committee_memberships.exists()
        ),

        "is_external": bool(
            profile and profile.is_external
        ),

        "institution": (
            institution.name if institution else ""
        ),

        "institution_id": (
            institution.id if institution else None
        ),

        "institution_type": (
            institution.type if institution else None
        ),
    }


# ==========================================
# GÉNÉRER LE COOKIE CSRF
# ==========================================

@require_GET
@ensure_csrf_cookie
def m1_csrf(request):

    return JsonResponse({
        "message": "CSRF initialisé"
    })


# ==========================================
# CONNEXION
# ==========================================

@require_POST
@csrf_protect
def m1_login(request):

    try:
        data = json.loads(request.body)

    except (ValueError, UnicodeDecodeError):

        return JsonResponse({
            "error": "Données invalides."
        }, status=400)

    if not isinstance(data, dict):

        return JsonResponse({
            "error": "Données invalides."
        }, status=400)

    username = data.get("username", "")
    password = data.get("password", "")

    if not isinstance(username, str) or not isinstance(password, str):

        return JsonResponse({
            "error": "Identifiants invalides."
        }, status=400)

    user = authenticate(
        request,
        username=username.strip(),
        password=password
    )

    if user is None:

        return JsonResponse({
            "error": "Identifiant ou mot de passe incorrect."
        }, status=401)

    # Autoriser les organisateurs, les responsables
    # N1, N2, N3, N4 et les chercheurs invités.

    if not has_m1_access(user):

        return JsonResponse({
            "error": (
                "Vous ne disposez pas d'un accès "
                "à cet espace."
            )
        }, status=403)

    login(request, user)

    return JsonResponse({
        "message": "Connexion réussie.",
        "user": get_user_data(user)
    })


# ==========================================
# UTILISATEUR ACTUELLEMENT CONNECTÉ
# ==========================================

@require_GET
def m1_me(request):

    if not request.user.is_authenticated:

        return JsonResponse({
            "error": "Utilisateur non connecté."
        }, status=401)

    if not has_m1_access(request.user):

        return JsonResponse({
            "error": "Accès non autorisé."
        }, status=403)

    return JsonResponse(
        get_user_data(request.user)
    )


# ==========================================
# DÉCONNEXION
# ==========================================

@require_POST
@csrf_protect
def m1_logout(request):

    logout(request)

    return JsonResponse({
        "message": "Déconnexion réussie."
    })