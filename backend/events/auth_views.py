
import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.views.decorators.csrf import (
    csrf_protect,
    ensure_csrf_cookie,
)
from django.views.decorators.http import require_GET, require_POST


# ==========================================
# VÉRIFIER L'ACCÈS À LA PLATEFORME
# ==========================================

def has_platform_access(user):
    return bool(
        user
        and user.is_authenticated
        and user.is_active
    )


# ==========================================
# INFORMATIONS UTILISATEUR
# ==========================================

def get_user_data(user):

    roles = list(
        user.groups.values_list("name", flat=True)
    )

    profile = getattr(user, "profile", None)

    memberships = user.committee_memberships.all()

    accepted_memberships = memberships.filter(
        invitation_status="ACCEPTED"
    )

    has_pending_invitations = memberships.filter(
        invitation_status="PENDING"
    ).exists()

    return {
        "id": user.id,

        "username": user.username,

        "email": user.email,

        "full_name": (
            user.get_full_name() or user.username
        ),

        "roles": roles,

        "has_committee_access": (
            accepted_memberships.exists()
            or has_pending_invitations
        ),

        "has_pending_invitations": (
            has_pending_invitations
        ),

        "is_volunteer": user.organisation_memberships.filter(
            role="VOLUNTEER"
        ).exists(),

        "is_organisation_member": user.organisation_memberships.exists(),

        "is_reviewer": accepted_memberships.filter(
            role="REVIEWER"
        ).exists(),

        "is_committee_president": accepted_memberships.filter(
            role="PRESIDENT"
        ).exists(),

        "is_external": bool(
            profile and profile.is_external
        ),

        "institution": (
            profile.institution.name
            if profile and profile.institution
            else ""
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
# CONNEXION GLOBALE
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

    username = username.strip()

    if not username or not password:

        return JsonResponse({
            "error": "Veuillez renseigner vos identifiants."
        }, status=400)

    user = authenticate(
        request,
        username=username,
        password=password
    )

    if user is None:

        return JsonResponse({
            "error": "Identifiant ou mot de passe incorrect."
        }, status=401)

    # Autoriser les comptes actifs de la plateforme.
    # Les permissions sont contrôlées par chaque module.

    if not has_platform_access(user):

        return JsonResponse({
            "error": "Accès à la plateforme non autorisé."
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

    if not has_platform_access(request.user):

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
