"""Passerelle SATIM/CIB simulee et webhook idempotent (IN-02).

Aucune donnee de carte n'est enregistree ni journalisee : le numero saisi sert
uniquement a decider du resultat, puis il est abandonne.
"""
import json
import re
import uuid

from django.conf import settings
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


PAGE_STYLE = """
*{box-sizing:border-box}
body{margin:0;padding:24px 16px;background:#f1f5f9;color:#0f172a;
font-family:'Segoe UI',system-ui,sans-serif}
main{max-width:440px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;
border-radius:14px;box-shadow:0 10px 30px rgba(15,23,42,.08);overflow:hidden}
.bandeau{display:flex;justify-content:space-between;align-items:center;
padding:16px 24px;background:#10233f;color:#fff;font-size:14px;font-weight:600}
.bandeau span:last-child{padding:3px 10px;border-radius:999px;background:#2563eb;font-size:12px}
.contenu{padding:24px}
h1{margin:0 0 16px;font-size:22px;color:#10233f}
.recap{margin:0 0 20px;padding:14px;border:1px solid #e2e8f0;border-radius:10px;
background:#f8fafc;font-size:14px;line-height:1.6;color:#334155}
.recap strong{display:block;margin-top:6px;font-size:24px;color:#10233f}
label{display:block;margin:14px 0 6px;font-size:13px;font-weight:600;color:#334155}
input{width:100%;min-height:46px;padding:10px 14px;border:1px solid #cbd5e1;
border-radius:10px;background:#f8fafc;font:inherit;font-size:16px;color:#0f172a}
input:focus{outline:0;background:#fff;border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.25)}
.ligne{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}
button,a.b{display:block;width:100%;min-height:46px;margin-top:16px;padding:12px;
border:0;border-radius:10px;background:#2563eb;color:#fff;font:inherit;font-size:16px;
font-weight:600;text-align:center;text-decoration:none;cursor:pointer}
button:hover,a.b:hover{background:#1d4ed8}
a.b.sec{background:#fff;color:#2563eb;border:1px solid #bfdbfe}
a.b.sec:hover{background:#eff6ff}
p{line-height:1.5}
.erreur{margin:12px 0;padding:10px 12px;border-left:4px solid #dc2626;border-radius:8px;
background:#fef2f2;color:#991b1b;font-size:14px}
.note{margin:16px 0 0;font-size:12px;color:#64748b;text-align:center}
.pied{padding:12px 24px;border-top:1px solid #e2e8f0;background:#f8fafc;
font-size:12px;color:#64748b;text-align:center}
"""

PAGE_SCRIPT = """
<script>
const c=document.querySelector('[name=card]'),e=document.querySelector('#exp');
if(c)c.addEventListener('input',()=>{c.value=c.value.replace(/\\D/g,'').slice(0,16).replace(/(.{4})/g,'$1 ').trim()});
if(e)e.addEventListener('input',()=>{const d=e.value.replace(/\\D/g,'').slice(0,4);e.value=d.length>2?d.slice(0,2)+'/'+d.slice(2):d});
</script>
"""


def page(body, status=200):
    response = HttpResponse(
        "<!doctype html><html lang='fr'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Paiement CIB (simulation)</title>"
        f"<style>{PAGE_STYLE}</style>"
        "<main><div class='bandeau'><span>SATIM · Paiement sécurisé</span>"
        "<span>CIB</span></div>"
        f"<div class='contenu'>{body}</div>"
        "<div class='pied'>Simulation : aucune somme réelle n'est débitée.</div></main>"
        f"{PAGE_SCRIPT}</html>",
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
        f"<div class='recap'>{escape(registration.event.title)}<br>"
        f"{escape(registration.full_name)}"
        f"<strong>{registration.amount} DA</strong></div>"
    )
    error = ""
    if request.method == "POST":
        number = re.sub(r"\s", "", request.POST.get("card", ""))
        if not re.fullmatch(r"\d{16}", number):
            error = "<p class='erreur'>Numéro de carte : 16 chiffres.</p>"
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
            + f"<a class='b sec' href='{base}/badge/'>Badge PDF</a>"
            + f"<a class='b sec' href='{base}/visa-letter/'>Lettre d'invitation (visa)</a>"
            + online
            + f"<a class='b sec' href='/mon-inscription/{registration.reference}'>Mon inscription</a>"
        )
    if request.method == "POST" and not error:
        return page(
            "<h1>Paiement refusé</h1>" + summary
            + "<p>Votre inscription reste en attente de paiement.</p>"
            + f"<a class='b' href='{gateway_url(registration.reference)}'>Réessayer</a>"
            + f"<a class='b sec' href='/mon-inscription/{registration.reference}'>Mon inscription</a>"
        )
    indice = (
        "<p class='note'>Test : la carte 4000 0000 0000 0002 est refusée, "
        "toute autre est acceptée.</p>"
        if settings.DEBUG
        else ""
    )
    return page(
        "<h1>Paiement sécurisé</h1>" + summary + error
        + "<form method='post' autocomplete='off'>"
        "<label for='card'>Numéro de carte</label>"
        "<input id='card' name='card' inputmode='numeric' "
        "placeholder='1234 5678 9012 3456' required>"
        "<div class='ligne'><div><label for='exp'>Expiration</label>"
        "<input id='exp' placeholder='MM/AA' maxlength='5' required></div>"
        "<div><label for='cvv'>Code (CVV)</label>"
        "<input id='cvv' type='password' inputmode='numeric' maxlength='4' required></div></div>"
        f"<button>Payer {registration.amount} DA</button></form>"
        + indice
    )
