"""Passerelle SATIM/CIB simulee et webhook idempotent (IN-02).

Aucune donnee de carte n'est enregistree ni journalisee : le numero saisi sert
uniquement a decider du resultat, puis il est abandonne.
"""
import json
import re
import uuid

from django.core import signing
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from events.models import Event
from registrations.models import Payment, Registration

from .online import join_url

ORDER_SALT = "satim.order.v1"
REFUSED_CARD = "4000000000000002"


def sign(order, reference, status):
    return salted_hmac(
        "satim.webhook.v1", f"{order}|{reference}|{status}", algorithm="sha256"
    ).hexdigest()


@transaction.atomic
def apply_notification(order, reference, status):
    """Applique une notification une seule fois par numero de commande."""
    registration = Registration.objects.select_for_update().get(
        reference=reference
    )
    known = Payment.objects.filter(idempotency_key=order).first()
    if known:
        return registration, known, True
    paid = Registration.PaymentStatus.PAID
    if hasattr(registration, "cancellation"):
        return registration, None, True
    if registration.payment_status == paid:
        return registration, registration.payments.filter(
            status=Payment.Status.SUCCESS
        ).first(), True
    success = status == "SUCCESS"
    payment = Payment.objects.create(
        registration=registration,
        idempotency_key=order,
        amount=registration.amount,
        status=Payment.Status.SUCCESS if success else Payment.Status.FAILED,
        confirmed_at=timezone.now() if success else None,
        failure_reason="" if success else "Paiement refusé (simulation)",
    )
    if success:
        registration.payment_status = paid
        registration.save(update_fields=["payment_status", "updated_at"])
    return registration, payment, False


@csrf_exempt  # appel serveur a serveur : l'authenticite vient de la signature
@require_POST
def webhook(request):
    try:
        body = json.loads(request.body)
        order = str(uuid.UUID(str(body["order"])))
        reference = str(uuid.UUID(str(body["reference"])))
        status = body["status"]
        signature = str(body["signature"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Notification invalide"}, status=400)
    if status not in ("SUCCESS", "FAILED") or not constant_time_compare(
        signature, sign(order, reference, status)
    ):
        return JsonResponse({"error": "Signature refusée"}, status=403)
    try:
        registration, payment, duplicate = apply_notification(
            order, reference, status
        )
    except Registration.DoesNotExist:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)
    return JsonResponse({
        "duplicate": duplicate,
        "payment_status": registration.payment_status,
        "transaction_ref": str(payment.transaction_ref) if payment else None,
    })


def gateway_url(reference):
    token = signing.dumps(
        {"order": str(uuid.uuid4()), "reference": str(reference)},
        salt=ORDER_SALT,
    )
    return f"/api/payments/satim/{token}/"


@csrf_exempt
@require_POST
def checkout(request, reference):
    registration = Registration.objects.filter(reference=reference).first()
    if registration is None:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)
    if registration.payment_status == Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Déjà payé"}, status=409)
    if registration.event.status == Event.Status.CANCELLED:
        return JsonResponse({"error": "Manifestation annulée"}, status=409)
    if hasattr(registration, "cancellation"):
        return JsonResponse({"error": "Inscription annulée"}, status=409)
    return JsonResponse({"payment_url": gateway_url(reference)})


def page(body, status=200):
    response = HttpResponse(
        "<!doctype html><html lang='fr'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Paiement CIB (simulation)</title>"
        "<style>body{font-family:system-ui;background:#f2f5fa;margin:0;padding:24px 16px}"
        "main{max-width:420px;margin:auto;background:#fff;border-radius:14px;padding:24px}"
        "input,button,a.b{display:block;box-sizing:border-box;width:100%;padding:12px;margin:8px 0;border-radius:9px;font:inherit}"
        "input{border:1px solid #cfd8e6}button,a.b{border:0;background:#0b5d3b;color:#fff;text-align:center;text-decoration:none}</style>"
        f"<main><small>SATIM · carte CIB · simulation</small>{body}</main></html>",
        status=status,
    )
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


@csrf_exempt  # le jeton signe de la commande fait autorite
def gateway(request, token):
    try:
        order = signing.loads(token, salt=ORDER_SALT, max_age=1800)
        registration = Registration.objects.select_related("event").get(
            reference=order["reference"]
        )
    except (signing.BadSignature, Registration.DoesNotExist, KeyError):
        return page("<h1>Commande invalide ou expirée</h1>", 404)
    if (
        registration.event.status == Event.Status.CANCELLED
        and registration.payment_status != Registration.PaymentStatus.PAID
    ):
        return page("<h1>Manifestation annulée</h1><p>Aucun paiement n'est attendu.</p>", 409)
    summary = (
        f"<p>{escape(registration.event.title)}<br>"
        f"{escape(registration.full_name)}<br>"
        f"<strong>{registration.amount} DA</strong></p>"
    )
    error = ""
    if request.method == "POST":
        number = re.sub(r"\s", "", request.POST.get("card", ""))
        if not re.fullmatch(r"\d{16}", number):
            error = "<p style='color:#b91c1c'>Numéro de carte : 16 chiffres.</p>"
        else:
            status = "FAILED" if number == REFUSED_CARD else "SUCCESS"
            registration, _, _ = apply_notification(
                order["order"], order["reference"], status
            )
    base = f"/api/payments/registrations/{registration.reference}"
    if registration.payment_status == Registration.PaymentStatus.PAID:
        online = ""
        if registration.attendance_mode == Registration.AttendanceMode.ONLINE:
            online = f"<a class='b' href='{escape(join_url(registration))}'>Mon lien de connexion</a>"
        return page(
            "<h1>Paiement accepté</h1>" + summary
            + f"<a class='b' href='{base}/receipt/'>Reçu PDF</a>"
            + f"<a class='b' href='{base}/badge/'>Badge PDF</a>"
            + f"<a class='b' href='{base}/visa-letter/'>Lettre d'invitation (visa)</a>"
            + online
            + "<p><a href='/inscription'>Retour au portail</a></p>"
        )
    if request.method == "POST" and not error:
        return page(
            "<h1>Paiement refusé</h1>" + summary
            + "<p>Votre inscription reste en attente de paiement.</p>"
            + f"<a class='b' href='{gateway_url(registration.reference)}'>Réessayer</a>"
        )
    return page(
        "<h1>Paiement sécurisé</h1>" + summary + error
        + "<form method='post' autocomplete='off'>"
        "<input name='card' inputmode='numeric' placeholder='Numéro de carte (16 chiffres)' required>"
        "<input placeholder='MM/AA' maxlength='5' required>"
        "<input type='password' inputmode='numeric' placeholder='CVV' maxlength='4' required>"
        "<button>Payer</button></form>"
        "<p><small>Carte 4000 0000 0000 0002 refusée, toute autre acceptée.</small></p>"
    )
