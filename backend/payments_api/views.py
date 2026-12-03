import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from registrations.models import RegistrationCategory, Registration


def categories(request, event_id):
    items = RegistrationCategory.objects.filter(
        event_id=event_id, is_active=True)
    data = [
        {"id": c.id, "name": c.name, "label": c.get_name_display(),
         "price": str(c.price)}
        for c in items
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt  # temporaire pour le developpement, a securiser plus tard
@require_POST
def register(request, event_id):
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    full_name = str(body.get("full_name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    category_id = body.get("category_id")

    if not full_name:
        return JsonResponse({"error": "Nom obligatoire"}, status=400)
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"error": "Email invalide"}, status=400)

    try:
        category = RegistrationCategory.objects.get(
            id=category_id, event_id=event_id, is_active=True
        )
    except (RegistrationCategory.DoesNotExist, ValueError, TypeError):
        return JsonResponse({"error": "Categorie invalide"}, status=400)

    # Le prix vient de la base, jamais du client
    try:
        reg = Registration.objects.create(
            event_id=event_id,
            full_name=full_name,
            email=email,
            category=category,
            amount=category.price,
        )
    except IntegrityError:
        return JsonResponse({"error": "Cet email est deja inscrit"}, status=409)

    return JsonResponse(
        {
            "reference": str(reg.reference),
            "amount": str(reg.amount),
            "payment_status": reg.payment_status,
        },
        status=201,
    )
