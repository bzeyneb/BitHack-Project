import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from registrations.models import RegistrationCategory, Registration, Payment
from django.utils import timezone

import io

from django.http import HttpResponse
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
import qrcode
from reportlab.lib.utils import ImageReader
from django.contrib.auth import get_user_model
from documents.models import Attendance, Document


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


def receipt(request, reference):
    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    payment = reg.payments.filter(status=Payment.Status.SUCCESS).first()
    if payment is None:
        return JsonResponse({"error": "Aucun paiement reussi"}, status=404)

    width, height = A4
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)

    # Bandeau de titre
    c.setFillColor(colors.HexColor("#1a6103"))
    c.rect(0, height - 110, width, 110, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 24)
    c.drawString(50, height - 60, "RECU DE PAIEMENT")
    c.setFont("Helvetica", 12)
    c.drawString(50, height - 85, reg.event.title)

    # Cadre des informations
    c.setStrokeColor(colors.HexColor("#c9ced6"))
    c.roundRect(50, height - 420, width - 100, 270, 10, fill=0, stroke=1)

    lignes = [
        ("Evenement", reg.event.title),
        ("Participant", reg.full_name),
        ("Email", reg.email),
        ("Categorie", reg.category.get_name_display()),
        ("Montant", f"{payment.amount} DA"),
        ("Date", f"{payment.confirmed_at:%d/%m/%Y %H:%M}"),
        ("Transaction", str(payment.transaction_ref)),
    ]
    y = height - 185
    for label, valeur in lignes:
        c.setFillColor(colors.HexColor("#6b7280"))
        c.setFont("Helvetica", 10)
        c.drawString(70, y, label.upper())
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(70, y - 16, valeur)
        y -= 36

    # Statut
    c.setFillColor(colors.HexColor("#16a34a"))
    c.roundRect(50, height - 485, 90, 30, 8, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(95, height - 475, "PAYÉ")

    c.save()
    buffer.seek(0)
    return HttpResponse(buffer.getvalue(), content_type="application/pdf")


def verify(request, reference):
    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"valid": False}, status=404)

    return JsonResponse(
        {
            "valid": reg.payment_status == Registration.PaymentStatus.PAID,
            "full_name": reg.full_name,
            "category": reg.category.get_name_display(),
            "event": reg.event.title,
            "payment_status": reg.payment_status,
        }
    )


def badge(request, reference):
    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Paiement requis"}, status=403)

    url = request.build_absolute_uri(
        f"/api/payments/registrations/{reg.reference}/verify/"
    )
    qr_img = qrcode.make(url, border=1)
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    W, H = 297, 420
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(W, H))

    beige = colors.HexColor("#f3ead9")
    beige_fonce = colors.HexColor("#f3ead9")
    marine = colors.HexColor("#1f3a5f")
    bleu = colors.HexColor("#3b6ea5")

    # Fond marine
    c.setFillColor(marine)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # Bandeau beige en haut
    c.setFillColor(beige)
    c.rect(0, H - 120, W, 120, fill=1, stroke=0)

    # Fente du cordon
    c.setFillColor(marine)
    c.roundRect(W / 2 - 30, H - 26, 60, 10, 5, fill=1, stroke=0)

    # Titre de l'evenement
    c.setFillColor(marine)
    c.setFont("Helvetica-Bold", 17)
    c.drawCentredString(W / 2, H - 70, reg.event.title[:26])
    c.setFillColor(bleu)
    c.setFont("Helvetica", 10)
    c.drawCentredString(W / 2, H - 92, "MANIFESTATION SCIENTIFIQUE")

    # Nom du participant
    c.setFillColor(beige)
    c.setFont("Helvetica-Bold", 25)
    c.drawCentredString(W / 2, H - 165, reg.full_name[:20])
    c.setFillColor(beige_fonce)
    c.setFont("Helvetica", 11)
    c.drawCentredString(W / 2, H - 185, reg.email[:36])

    # Trait decoratif
    c.setStrokeColor(beige_fonce)
    c.setLineWidth(2)
    c.line(W / 2 - 25, H - 198, W / 2 + 25, H - 198)

    # Role : rectangle ajuste au texte
    role = reg.category.get_name_display().upper()
    c.setFont("Helvetica-Bold", 16)
    largeur_texte = c.stringWidth(role, "Helvetica-Bold", 16)
    rect_w = largeur_texte + 40
    c.setFillColor(beige_fonce)
    c.roundRect((W - rect_w) / 2, H - 250, rect_w, 34, 6, fill=1, stroke=0)
    c.setFillColor(marine)
    c.drawCentredString(W / 2, H - 238, role)

    # QR Code encadre (plus bas, sans chevauchement)
    c.setFillColor(colors.white)
    c.setStrokeColor(beige_fonce)
    c.setLineWidth(3)
    c.roundRect((W - 110) / 2, 45, 110, 110, 8, fill=1, stroke=1)
    c.drawImage(ImageReader(qr_buffer), (W - 98) / 2, 51, width=98, height=98)

    c.setFillColor(beige_fonce)
    c.setFont("Helvetica", 8)
    c.drawCentredString(
        W / 2, 25, "Scanner le QR Code pour verifier l'inscription")

    c.save()
    buffer.seek(0)
    return HttpResponse(buffer.getvalue(), content_type="application/pdf")


@csrf_exempt  # temporaire pour le developpement, a securiser plus tard
@require_POST
def check_in(request, reference):
    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Paiement requis"}, status=403)

    # Temporaire : le pointeur est le premier superutilisateur.
    # Plus tard, ce sera l'utilisateur ATS connecte.
    pointeur = get_user_model().objects.filter(is_superuser=True).first()
    if pointeur is None:
        return JsonResponse({"error": "Aucun utilisateur ATS"}, status=500)

    attendance, created = Attendance.objects.get_or_create(
        registration=reg, defaults={"checked_by": pointeur}
    )

    return JsonResponse(
        {
            "full_name": reg.full_name,
            "category": reg.category.get_name_display(),
            "already_checked_in": not created,
            "checked_at": attendance.checked_at.isoformat(),
        }
    )
