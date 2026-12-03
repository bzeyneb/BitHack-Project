import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from registrations.models import RegistrationCategory, Registration, Payment
from django.utils import timezone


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


@csrf_exempt  # temporaire pour le developpement, a securiser plus tard
@require_POST
def pay(request, reference):
    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if reg.payment_status == Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Deja paye"}, status=409)

    # Simulation : "fail" force un echec, sinon succes
    succes = body.get("outcome", "success") != "fail"

    payment = Payment.objects.create(registration=reg, amount=reg.amount)
    if succes:
        payment.status = Payment.Status.SUCCESS
        payment.confirmed_at = timezone.now()
        reg.payment_status = Registration.PaymentStatus.PAID
    else:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = "Paiement refuse (simulation)"
        reg.payment_status = Registration.PaymentStatus.FAILED
    payment.save()
    reg.save()

    return JsonResponse(
        {
            "transaction_ref": str(payment.transaction_ref),
            "status": payment.status,
            "payment_status": reg.payment_status,
        }
    )
