import csv
import io
import json
import os
from functools import wraps

import qrcode
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from events.models import Event, OrganisationMember
from documents.models import Attendance, Attestation, Document
from registrations.models import RegistrationCategory, Registration, Payment
from .online import join_url
from .models import EventATS, EventCapacity
from .permissions import IsATS
from core.models import AuditLog
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status


# ---------------------------------------------------------------
# Limitation du nombre de requetes (contre les abus et le brute-force)
# ---------------------------------------------------------------
def _ip_client(request):
    # Ne pas faire confiance aux en-tetes proxy sans configuration verifiee.
    return request.META.get("REMOTE_ADDR", "inconnue")


def _compter(cle, fenetre):
    """Incremente un compteur qui expire apres `fenetre` secondes."""
    cache.add(cle, 0, fenetre)
    try:
        return cache.incr(cle)
    except ValueError:
        cache.set(cle, 1, fenetre)
        return 1


def limiter(nom, maximum, fenetre):
    """Refuse (429) au-dela de `maximum` appels par adresse IP et par `fenetre` secondes."""

    def decorateur(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if _compter(f"limite:{nom}:{_ip_client(request)}", fenetre) > maximum:
                return JsonResponse(
                    {"error": "Trop de requetes, reessayez plus tard"}, status=429
                )
            return view(request, *args, **kwargs)

        return wrapper

    return decorateur


# Categories gratuites attribuees par l'organisateur, jamais en libre-service.
RESERVED_CATEGORIES = ("GUEST", "VOLUNTEER")


def public_categories(event_id):
    return RegistrationCategory.objects.filter(
        event_id=event_id,
        is_active=True,
        event__status=Event.Status.PUBLISHED,
    ).exclude(name__in=RESERVED_CATEGORIES)


def remaining_onsite(event_id):
    """Places presentielles restantes, ou None sans limite."""
    limit = EventCapacity.objects.filter(event_id=event_id).first()
    if limit is None:
        return None
    taken = Registration.objects.filter(
        event_id=event_id,
        attendance_mode=Registration.AttendanceMode.ONSITE,
    ).count()
    return max(limit.onsite_capacity - taken, 0)


def availability(request, event_id):
    return JsonResponse({"onsite_remaining": remaining_onsite(event_id)})


def categories(request, event_id):
    items = public_categories(event_id)
    data = [
        {"id": c.id, "name": c.name, "label": c.get_name_display(),
         "price": str(c.price),
         "online_price": None if c.online_price is None else str(c.online_price)}
        for c in items
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt  # Route publique de simulation, sans autorisation fondee sur la session
@require_POST
@limiter("inscription", 120, 600)
def register(request, event_id):
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "JSON invalide"}, status=400)

    if not isinstance(body, dict):
        return JsonResponse({"error": "Format de requete invalide"}, status=400)

    full_name = str(body.get("full_name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    category_id = body.get("category_id")

    if not full_name:
        return JsonResponse({"error": "Nom obligatoire"}, status=400)
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"error": "Email invalide"}, status=400)

    if body.get("consent") is not True:
        return JsonResponse(
            {"error": "Votre consentement est obligatoire"}, status=400
        )

    mode = body.get("attendance_mode", Registration.AttendanceMode.ONSITE)
    if mode not in Registration.AttendanceMode.values:
        return JsonResponse({"error": "Mode de participation invalide"}, status=400)

    try:
        category = public_categories(event_id).get(id=category_id)
    except (RegistrationCategory.DoesNotExist, ValueError, TypeError):
        return JsonResponse({"error": "Categorie invalide"}, status=400)

    account = request.user
    if not (account.is_authenticated and account.email.lower() == email):
        account = None

    # Le prix vient de la base, jamais du client
    try:
        with transaction.atomic():
            # Verrou sur l'evenement : deux demandes ne prennent pas la
            # meme derniere place.
            event = Event.objects.select_for_update().get(pk=event_id)
            if event.end_date and event.end_date < timezone.now():
                return JsonResponse(
                    {"error": "Les inscriptions sont closes"}, status=400
                )
            refused = {
                Event.Format.ONSITE: Registration.AttendanceMode.ONLINE,
                Event.Format.ONLINE: Registration.AttendanceMode.ONSITE,
            }.get(event.format)
            if mode == refused:
                return JsonResponse(
                    {"error": f"Manifestation {event.get_format_display().lower()} : "
                              "ce mode de participation n'est pas propose"},
                    status=400
                )
            amount = category.price
            if (
                mode == Registration.AttendanceMode.ONLINE
                and category.online_price is not None
            ):
                amount = category.online_price
            if (
                mode == Registration.AttendanceMode.ONSITE
                and remaining_onsite(event_id) == 0
            ):
                return JsonResponse(
                    {"error": "Capacite en presentiel atteinte"}, status=409
                )
            reg = Registration.objects.create(
                event=event,
                user=account,
                full_name=full_name,
                email=email,
                category=category,
                amount=amount,
                attendance_mode=mode,
                consent_at=timezone.now(),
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


@csrf_exempt
@require_POST
@limiter("paiement", 120, 600)
@transaction.atomic
def pay(request, reference):
    try:
        body = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "JSON invalide"},
            status=400
        )

    if not isinstance(body, dict):
        return JsonResponse(
            {"error": "Format de requete invalide"},
            status=400
        )

    # Validation du resultat simule
    outcome = body.get("outcome", "success")

    if outcome not in ("success", "fail"):
        return JsonResponse(
            {"error": "Outcome invalide"},
            status=400
        )

    # Verrouillage de l'inscription
    try:
        reg = Registration.objects.select_for_update().get(
            reference=reference
        )
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse(
            {"error": "Inscription introuvable"},
            status=404
        )

    # Prevention du double paiement
    if reg.payment_status == Registration.PaymentStatus.PAID:
        return JsonResponse(
            {"error": "Deja paye"},
            status=409
        )

    # Simulation uniquement : aucune API bancaire
    succes = outcome == "success"

    payment = Payment(
        registration=reg,
        amount=reg.amount
    )

    if succes:
        payment.status = Payment.Status.SUCCESS
        payment.confirmed_at = timezone.now()
        reg.payment_status = Registration.PaymentStatus.PAID
    else:
        payment.status = Payment.Status.FAILED
        payment.failure_reason = "Paiement refuse (simulation)"
        reg.payment_status = Registration.PaymentStatus.PENDING

    payment.save()

    reg.save(
        update_fields=["payment_status", "updated_at"]
    )

    data = {
        "transaction_ref": str(payment.transaction_ref),
        "status": payment.status,
        "payment_status": reg.payment_status,
    }
    if succes and reg.attendance_mode == Registration.AttendanceMode.ONLINE:
        data["join_url"] = join_url(reg)
    return JsonResponse(data)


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

    # QR Code de verification (page publique)
    frontend = os.environ.get("FRONTEND_URL", settings.FRONTEND_URL).rstrip("/")
    qr_img = qrcode.make(
        f"{frontend}/verifier-inscription/{reg.reference}", border=1)
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#c9ced6"))
    c.roundRect(width - 190, height - 585, 140, 140, 8, fill=1, stroke=1)
    c.drawImage(
        ImageReader(qr_buffer), width - 182, height - 577, width=124, height=124
    )
    c.setFillColor(colors.HexColor("#6b7280"))
    c.setFont("Helvetica", 8)
    c.drawCentredString(width - 120, height - 598, "Verifier ce recu")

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

    frontend = os.environ.get("FRONTEND_URL", settings.FRONTEND_URL).rstrip("/")
    url = f"{frontend}/verifier-inscription/{reg.reference}"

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


# Authentification ATS via la session globale Django.
@api_view(["POST"])
@permission_classes([IsATS])
def ats_login(request):
    return Response({"username": request.user.username})


def ats_scope(user):
    institution_id = getattr(getattr(user, "profile", None), "institution_id", None)
    if institution_id is None:
        return EventATS.objects.none()
    return EventATS.objects.filter(user=user, event__institution_id=institution_id)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def check_in(request, reference):

    registration = (
        Registration.objects
        .select_for_update()
        .filter(reference=reference)
        .first()
    )

    if registration is None:
        return Response(
            {"error": "Inscription introuvable."},
            status=status.HTTP_404_NOT_FOUND
        )

    # Benevole de cet evenement, ou agent ATS affecte et de la meme entite
    volunteer = OrganisationMember.objects.filter(
        event_id=registration.event_id, user=request.user, role="VOLUNTEER"
    ).exists()

    if not volunteer:
        profile = getattr(request.user, "profile", None)
        if not IsATS().has_permission(request, None):
            return Response(
                {"error": "Pointage reserve aux agents ATS et aux benevoles."},
                status=status.HTTP_403_FORBIDDEN
            )
        if (
            profile is None
            or profile.institution_id is None
            or profile.institution_id
            != registration.event.institution_id
        ):
            return Response(
                {"error": "Manifestation hors de votre périmètre."},
                status=status.HTTP_403_FORBIDDEN
            )
        if not EventATS.objects.filter(event_id=registration.event_id, user=request.user).exists():
            return Response({"error": "Vous n'etes pas affecte a cet evenement"}, status=403)

    # Vérification du paiement
    if registration.payment_status != Registration.PaymentStatus.PAID:
        return Response(
            {"error": "Le paiement doit ├¬tre confirmé."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # Pointage unique
    attendance, created = Attendance.objects.get_or_create(
        registration=registration,
        defaults={
            "checked_by": request.user
        }
    )

    # Journalisation du premier pointage
    if created:
        AuditLog.objects.create(
            actor=request.user,
            event=registration.event,
            action=AuditLog.Action.CHECK_IN,
            target_type="Attendance",
            target_id=str(attendance.pk),
            details={
                "registration_reference": str(registration.reference),
                "checked_at": attendance.checked_at.isoformat()
            }
        )

    return Response(
        {
            "full_name": registration.full_name,
            "category": registration.category.get_name_display(),
            "already_checked_in": not created,
            "checked_at": attendance.checked_at.isoformat()
        },
        status=status.HTTP_200_OK
    )


@api_view(["GET"])
@permission_classes([IsATS])
def ats_events(request):
    """Evenements auxquels le compte ATS connecte est affecte."""
    items = ats_scope(request.user).select_related("event")
    data = [{"id": a.event_id, "title": a.event.title} for a in items]
    return JsonResponse(data, safe=False)


@api_view(["GET"])
@permission_classes([IsATS])
def ats_registrations(request, event_id):
    """Liste des inscrits d'un evenement, avec paiement et presence."""
    if not ats_scope(request.user).filter(event_id=event_id).exists():
        return JsonResponse(
            {"error": "Vous n'etes pas affecte a cet evenement"}, status=403
        )

    regs = (
        Registration.objects.filter(event_id=event_id)
        .select_related("category")
        .order_by("full_name")
    )
    presents = set(
        Attendance.objects.filter(registration__event_id=event_id).values_list(
            "registration_id", flat=True
        )
    )
    rows = [
        {
            "reference": str(r.reference),
            "full_name": r.full_name,
            "email": r.email,
            "category": r.category.get_name_display(),
            "payment_status": r.payment_status,
            "present": r.pk in presents,
        }
        for r in regs
    ]
    stats = {
        "registered": len(rows),
        "paid": sum(
            1 for r in regs if r.payment_status == Registration.PaymentStatus.PAID
        ),
        "present": sum(1 for x in rows if x["present"]),
    }
    response = JsonResponse({"stats": stats, "registrations": rows})
    response["Cache-Control"] = "private, no-store"
    return response


def _cellule_csv(valeur):
    """Neutralise les formules (= + - @) pour qu'Excel ne les execute pas."""
    texte = str(valeur)
    if texte[:1] in ("=", "+", "-", "@", "\t", "\r"):
        texte = "'" + texte
    return texte


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def ats_export_csv(request, event_id):
    """Export CSV de la liste des inscrits (organisateur ou ATS affecte)."""
    organizer = Event.objects.filter(
        pk=event_id, organizer=request.user
    ).exists()
    assigned = (
        IsATS().has_permission(request, None)
        and ats_scope(request.user).filter(event_id=event_id).exists()
    )
    if not (organizer or assigned):
        return JsonResponse(
            {"error": "Vous n'etes pas affecte a cet evenement"}, status=403
        )

    regs = (
        Registration.objects.filter(event_id=event_id)
        .select_related("category")
        .order_by("full_name")
    )
    presents = set(
        Attendance.objects.filter(registration__event_id=event_id).values_list(
            "registration_id", flat=True
        )
    )

    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = (
        f'attachment; filename="inscrits-evenement-{event_id}.csv"'
    )
    reponse.write("\ufeff")  # pour que les accents s'affichent bien dans Excel
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(["Reference", "Nom", "Email",
                      "Categorie", "Paiement", "Present"])
    for r in regs:
        ecrivain.writerow(
            [
                _cellule_csv(r.reference),
                _cellule_csv(r.full_name),
                _cellule_csv(r.email),
                _cellule_csv(r.category.get_name_display()),
                _cellule_csv(r.payment_status),
                "oui" if r.pk in presents else "non",
            ]
        )
    reponse["Cache-Control"] = "private, no-store"
    return reponse


def verify_certificate(request, code):
    try:
        doc = Document.objects.select_related("registration__event").get(
            verification_code=code,
            document_type=Document.DocumentType.CERTIFICATE,
        )
    except (Document.DoesNotExist, ValueError):
        return _verify_attestation(code)

    reg = doc.registration
    return JsonResponse(
        {
            "valid": not doc.is_revoked,
            "full_name": reg.full_name,
            "event": reg.event.title,
            "issued_at": doc.generated_at.isoformat(),
            "kind_label": "Participation",
        }
    )


def _verify_attestation(code):
    item = (
        Attestation.objects.select_related("event")
        .filter(verification_code=code)
        .first()
    )
    if item is None:
        return JsonResponse({"valid": False}, status=404)
    return JsonResponse(
        {
            "valid": not item.is_revoked,
            "full_name": item.full_name,
            "event": item.event.title,
            "issued_at": item.generated_at.isoformat(),
            "kind_label": item.get_kind_display(),
        }
    )


def attestation_ouverte(evenement):
    return evenement.end_date is not None and timezone.now() >= evenement.end_date


def certificate(request, reference):
    from pathlib import Path

    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Paiement requis"}, status=403)

    if not Attendance.objects.filter(registration=reg).exists():
        return JsonResponse({"error": "Presence non confirmee"}, status=403)

    if not attestation_ouverte(reg.event):
        return JsonResponse(
            {"error": "L'attestation sera disponible apres la fin de l'evenement"},
            status=403,
        )

    doc, _ = Document.objects.get_or_create(
        registration=reg,
        document_type=Document.DocumentType.CERTIFICATE,
    )
    if doc.is_revoked:
        return JsonResponse({"error": "Attestation revoquee"}, status=403)

    frontend = os.environ.get("FRONTEND_URL", settings.FRONTEND_URL).rstrip("/")
    url = f"{frontend}/verification/{doc.verification_code}"

    qr_img = qrcode.make(url, border=1)
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    W, H = A4[1], A4[0]  # A4 paysage
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(W, H))

    marine = colors.HexColor("#1f3a5f")
    bleu = colors.HexColor("#3b6ea5")

    # Fond et cadre : image Canva (sinon fond beige de secours)
    fond = Path(__file__).resolve().parent / "assets" / "fond_attestation.png"
    if fond.exists():
        c.drawImage(str(fond), 0, 0, width=W, height=H)
    else:
        c.setFillColor(colors.HexColor("#f3ead9"))
        c.rect(0, 0, W, H, fill=1, stroke=0)

    # Titre
    c.setFillColor(marine)
    c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(W / 2, H - 140, "ATTESTATION DE PARTICIPATION")

    c.setFillColor(bleu)
    c.setFont("Helvetica", 14)
    c.drawCentredString(W / 2, H - 190, "Il est certifie que")

    # Nom
    c.setFillColor(marine)
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(W / 2, H - 245, reg.full_name[:40])

    c.setFillColor(bleu)
    c.setFont("Helvetica", 14)
    c.drawCentredString(
        W / 2, H - 290,
        f"a participe en qualite de {reg.category.get_name_display().lower()} a"
    )

    # Evenement
    c.setFillColor(marine)
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(W / 2, H - 330, reg.event.title[:50])

    # Date de delivrance
    c.setFillColor(bleu)
    c.setFont("Helvetica", 11)
    c.drawString(140, 80, f"Delivree le {doc.generated_at:%d/%m/%Y}")

    # QR Code de verification
    c.setFillColor(colors.white)
    c.roundRect(W - 180, 62, 100, 100, 6, fill=1, stroke=0)
    c.drawImage(ImageReader(qr_buffer), W - 175, 67, width=90, height=90)
    c.setFillColor(marine)
    c.setFont("Helvetica", 8)
    c.drawCentredString(W - 130, 50, "Verifier l'authenticite")

    c.save()
    buffer.seek(0)
    return HttpResponse(buffer.getvalue(), content_type="application/pdf")
