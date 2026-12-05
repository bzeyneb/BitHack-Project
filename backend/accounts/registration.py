"""Creation de compte pour les auteurs et participants externes."""
import json

from django.contrib.auth import get_user_model, login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from core.models import AuditLog
from events.auth_views import get_user_data
from payments_api.views import limiter

from .models import Institution, UserProfile

User = get_user_model()

FIELDS = {
    "first_name": "Prénom",
    "last_name": "Nom",
    "email": "Adresse e-mail",
    "institution": "Établissement",
    "country": "Pays",
}


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


@require_POST
@csrf_protect
@limiter("compte", 20, 3600)
def register_external(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return error("Données invalides.")
    if not isinstance(data, dict):
        return error("Données invalides.")

    values = {key: " ".join(str(data.get(key, "")).split()) for key in FIELDS}
    for key, label in FIELDS.items():
        if not values[key]:
            return error(f"{label} : champ obligatoire.")
        if len(values[key]) > 150:
            return error(f"{label} : 150 caractères au plus.")
    values["country"] = values["country"][:100]
    email = values["email"].lower()
    try:
        validate_email(email)
    except ValidationError:
        return error("Adresse e-mail invalide.")

    # RG-12 (loi 18-07) : consentement explicite.
    if data.get("consent") is not True:
        return error("Votre consentement est obligatoire.")

    if (
        User.objects.filter(email__iexact=email).exists()
        or User.objects.filter(username__iexact=email).exists()
    ):
        return error("Un compte existe déjà avec cette adresse.", 409)

    password = data.get("password", "")
    if not isinstance(password, str) or len(password) > 128:
        return error("Mot de passe invalide.")
    user = User(
        username=email,
        email=email,
        first_name=values["first_name"],
        last_name=values["last_name"],
    )
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        return error(" ".join(exc.messages))
    user.set_password(password)

    try:
        with transaction.atomic():
            user.save()
            # Un externe ne rejoint jamais une entite interne.
            institution = Institution.objects.filter(
                name__iexact=values["institution"],
                type=Institution.InstitutionType.EXTERNAL,
            ).first() or Institution.objects.create(
                name=values["institution"],
                country=values["country"],
                type=Institution.InstitutionType.EXTERNAL,
            )
            UserProfile.objects.create(
                user=user, institution=institution, is_external=True
            )
            AuditLog.objects.create(
                actor=user,
                action=AuditLog.Action.CREATE,
                target_type="User",
                target_id=str(user.pk),
                details={"operation": "EXTERNAL_SIGNUP", "consent": True},
            )
    except IntegrityError:
        return error("Un compte existe déjà avec cette adresse.", 409)

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return JsonResponse({"user": get_user_data(user)}, status=201)
