import csv
import io
import json
import os
from functools import wraps

import qrcode
from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from documents.models import Attendance, Document
from registrations.models import RegistrationCategory, Registration, Payment
from . import mailing, places
from .models import (
    CategoryOnlinePrice,
    EventATS,
    EventConfig,
    RegistrationInfo,
    WaitingEntry,
)
import hashlib
import hmac

from django.core.exceptions import ValidationError
from django.db import transaction

from events.models import Event
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt


# ---------------------------------------------------------------
# Limitation du nombre de requetes (contre les abus et le brute-force)
# ---------------------------------------------------------------
def _ip_client(request):
    # Derriere le proxy de l'hebergeur, la derniere adresse de
    # X-Forwarded-For est celle ajoutee par le proxy (non falsifiable).
    transmis = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if transmis:
        return transmis.split(",")[-1].strip()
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


def _tarif(category, mode):
    """Tarif de la categorie selon le mode (RG-09) : le tarif en ligne peut differer."""
    if mode == RegistrationInfo.Mode.ONLINE:
        en_ligne = CategoryOnlinePrice.objects.filter(
            category=category).first()
        if en_ligne is not None:
            return en_ligne.price
    return category.price


def categories(request, event_id):
    items = RegistrationCategory.objects.filter(
        event_id=event_id, is_active=True)
    data = [
        {"id": c.id, "name": c.name, "label": c.get_name_display(),
         "price": str(_tarif(c, RegistrationInfo.Mode.ONSITE)),
         "online_price": str(_tarif(c, RegistrationInfo.Mode.ONLINE))}
        for c in items
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt  # sans risque : route publique, sans cookie de session
@require_POST
@limiter("inscription", 120, 600)
def register(request, event_id):
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    full_name = str(body.get("full_name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    category_id = body.get("category_id")
    mode = body.get("mode", RegistrationInfo.Mode.ONSITE)

    if not full_name:
        return JsonResponse({"error": "Nom obligatoire"}, status=400)
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"error": "Email invalide"}, status=400)
    if mode not in RegistrationInfo.Mode.values:
        return JsonResponse({"error": "Mode invalide"}, status=400)
    # RG-12 : consentement explicite (loi 18-07)
    if body.get("consent") is not True:
        return JsonResponse(
            {"error": "Le consentement au traitement des donnees est obligatoire"},
            status=400,
        )

    try:
        category = RegistrationCategory.objects.get(
            id=category_id, event_id=event_id, is_active=True
        )
    except (RegistrationCategory.DoesNotExist, ValueError, TypeError):
        return JsonResponse({"error": "Categorie invalide"}, status=400)

    # IN-05 : jeton recu par e-mail quand une place s'est liberee
    jeton_attente = body.get("waitlist_token")

    try:
        with transaction.atomic():
            # RG-10 : capacite maximale en presentiel (verrou contre les inscriptions simultanees)
            EventConfig.objects.select_for_update().filter(event_id=event_id).first()

            entree = None
            if mode == RegistrationInfo.Mode.ONSITE:
                if jeton_attente:
                    try:
                        entree = WaitingEntry.objects.select_for_update().filter(
                            token=jeton_attente,
                            event_id=event_id,
                            email=email,
                            converted_at__isnull=True,
                            expires_at__gt=timezone.now(),
                        ).first()
                    except (ValidationError, ValueError):
                        entree = None
                    if entree is None:
                        return JsonResponse(
                            {"error": "Ce lien de la liste d'attente a expire ou n'est plus valide"},
                            status=410,
                        )
                elif places.places_libres(event_id) == 0:
                    return JsonResponse(
                        {
                            "error": "Inscriptions en presentiel closes : capacite atteinte",
                            "waitlist": True,
                        },
                        status=409,
                    )

            # Le prix vient de la base, jamais du client
            reg = Registration.objects.create(
                event_id=event_id,
                full_name=full_name,
                email=email,
                category=category,
                amount=_tarif(category, mode),
            )
            if reg.amount == 0:
                # RG-09 : inscription gratuite, confirmee sans paiement
                Payment.objects.create(
                    registration=reg,
                    amount=0,
                    status=Payment.Status.SUCCESS,
                    confirmed_at=timezone.now(),
                )
                reg.payment_status = Registration.PaymentStatus.PAID
                reg.save()
            info = RegistrationInfo.objects.create(
                registration=reg, mode=mode, consent_at=timezone.now()
            )
            if entree is not None:
                entree.converted_at = timezone.now()
                entree.save(update_fields=["converted_at"])
    except IntegrityError:
        return JsonResponse({"error": "Cet email est deja inscrit"}, status=409)

    if reg.payment_status == Registration.PaymentStatus.PAID:
        mailing.confirmation_paiement(reg)

    return JsonResponse(
        {
            "reference": str(reg.reference),
            "amount": str(reg.amount),
            "payment_status": reg.payment_status,
            "mode": mode,
            "personal_token": str(info.personal_token) if mode == "ONLINE" else None,
        },
        status=201,
    )


@csrf_exempt  # sans risque : route publique, sans cookie de session
@require_POST
@limiter("paiement", 120, 600)
def pay(request, reference):
    try:
        body = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if hasattr(reg, "cancellation"):
        return JsonResponse({"error": "Inscription annulee"}, status=409)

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
        # L'inscription reste « en attente de paiement » : le paiement peut etre relance
        reg.payment_status = Registration.PaymentStatus.PENDING
    payment.save()
    reg.save()

    if succes:
        mailing.confirmation_paiement(reg)

    return JsonResponse(
        {
            "transaction_ref": str(payment.transaction_ref),
            "status": payment.status,
            "payment_status": reg.payment_status,
        }
    )


@csrf_exempt  # sans risque : appel serveur a serveur, authentifie par signature HMAC
@require_POST
@limiter("webhook", 300, 600)
def payment_webhook(request):
    secret = os.environ.get("PAYMENT_WEBHOOK_SECRET", "")
    if not secret:
        return JsonResponse({"error": "Webhook non configure"}, status=503)

    signature = request.headers.get("X-Signature", "")
    attendue = hmac.new(secret.encode(), request.body,
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, attendue):
        return JsonResponse({"error": "Signature invalide"}, status=401)

    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    statut = body.get("status")
    if statut not in ("SUCCESS", "FAILED"):
        return JsonResponse({"error": "Statut invalide"}, status=400)

    with transaction.atomic():
        try:
            payment = Payment.objects.select_for_update().get(
                transaction_ref=body.get("transaction_ref")
            )
        except (Payment.DoesNotExist, ValueError, ValidationError):
            return JsonResponse({"error": "Transaction introuvable"}, status=404)

        reg = Registration.objects.select_for_update().get(pk=payment.registration_id)

        # Idempotence : un evenement deja traite ne change plus rien
        deja_traite = payment.status != Payment.Status.PENDING and not (
            payment.status == Payment.Status.FAILED and statut == "SUCCESS"
        )
        if deja_traite or (
            statut == "SUCCESS" and reg.payment_status == Registration.PaymentStatus.PAID
        ):
            return JsonResponse(
                {"received": True, "already_processed": True, "status": payment.status}
            )

        if statut == "SUCCESS":
            payment.status = Payment.Status.SUCCESS
            payment.confirmed_at = timezone.now()
            payment.failure_reason = ""
            reg.payment_status = Registration.PaymentStatus.PAID
        else:
            payment.status = Payment.Status.FAILED
            payment.failure_reason = "Paiement refuse par la passerelle"
            reg.payment_status = Registration.PaymentStatus.PENDING
        payment.save()
        reg.save()

    if payment.status == Payment.Status.SUCCESS:
        mailing.confirmation_paiement(reg)

    return JsonResponse(
        {"received": True, "already_processed": False, "status": payment.status}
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
    y = height - 178  # modifié (était 185)
    for label, valeur in lignes:
        c.setFillColor(colors.HexColor("#6b7280"))
        c.setFont("Helvetica", 10)
        c.drawString(70, y, label.upper())
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(70, y - 16, valeur)
        y -= 33  # modifié (était 36)

    # Statut
    c.setFillColor(colors.HexColor("#16a34a"))
    c.roundRect(50, height - 485, 90, 30, 8, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(95, height - 475, "PAYÉ")

    # QR Code de verification (page publique)
    frontend = os.environ.get("FRONTEND_URL", "http://localhost:5173")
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


@limiter("statut", 120, 600)
def registration_status(request, reference):
    """Etat d'une inscription : ce que le participant peut telecharger."""
    try:
        reg = Registration.objects.select_related("event", "category").get(
            reference=reference
        )
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    paye = reg.payment_status == Registration.PaymentStatus.PAID
    present = Attendance.objects.filter(registration=reg).exists()
    info = RegistrationInfo.objects.filter(registration=reg).first()
    en_ligne = info is not None and info.mode == RegistrationInfo.Mode.ONLINE
    return JsonResponse(
        {
            "mode": info.mode if info else RegistrationInfo.Mode.ONSITE,
            "personal_token": str(info.personal_token) if en_ligne else None,
            "reference": str(reg.reference),
            "full_name": reg.full_name,
            "category": reg.category.get_name_display(),
            "event": reg.event.title,
            "amount": str(reg.amount),
            "payment_status": reg.payment_status,
            "receipt_available": paye,
            "badge_available": paye,
            "present": present,
            "certificate_available": present and attestation_ouverte(reg.event),
            "event_end": reg.event.end_date.isoformat() if reg.event.end_date else None,
            "cancelled": hasattr(reg, "cancellation"),
            "refund_amount": (
                str(reg.cancellation.refund_amount)
                if hasattr(reg, "cancellation") and reg.cancellation.was_paid
                else None
            ),
        }
    )


def badge(request, reference):
    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Paiement requis"}, status=403)

    frontend = os.environ.get("FRONTEND_URL", "http://localhost:5173")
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


# ---------------------------------------------------------------
# Authentification du personnel ATS (jeton signe, 8 heures)
# ---------------------------------------------------------------
JETON_ATS_SEL = "ats-token"
JETON_ATS_DUREE = 8 * 3600  # 8 heures
ECHECS_ATS_MAX = 10  # tentatives de connexion ratees autorisees
ECHECS_ATS_FENETRE = 900  # par periode de 15 minutes


def _est_personnel_accueil(user):
    """ATS (groupe A3), ou benevole (groupe A1) explicitement affecte a un evenement."""
    groupes = set(user.groups.values_list("name", flat=True))
    if "A3" in groupes:
        return True
    return "A1" in groupes and EventATS.objects.filter(user=user).exists()


def ats_required(view):
    """Reserve une vue aux comptes du groupe ATS (jeton dans l'en-tete Authorization)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        entete = request.headers.get("Authorization", "")
        jeton = entete[7:] if entete.startswith("Bearer ") else ""
        User = get_user_model()
        try:
            data = signing.loads(jeton, salt=JETON_ATS_SEL,
                                 max_age=JETON_ATS_DUREE)
            user = User.objects.get(pk=data["uid"], is_active=True)
        except (signing.BadSignature, User.DoesNotExist, KeyError):
            return JsonResponse({"error": "Authentification requise"}, status=401)
        if not _est_personnel_accueil(user):
            return JsonResponse({"error": "Acces reserve a l'ATS"}, status=403)
        request.ats_user = user
        return view(request, *args, **kwargs)

    return wrapper


@csrf_exempt  # sans risque : authentification par en-tete, pas par cookie
@require_POST
def ats_login(request):
    try:
        body = json.loads(request.body)
    except ValueError:
        return JsonResponse({"error": "Requete invalide"}, status=400)

    identifiant = str(body.get("username", ""))[:150]
    cle_echecs = f"echecs-ats:{identifiant.lower()}"
    if cache.get(cle_echecs, 0) >= ECHECS_ATS_MAX:
        return JsonResponse(
            {"error": "Trop de tentatives, reessayez dans 15 minutes"}, status=429
        )

    user = authenticate(request, username=identifiant,
                        password=body.get("password"))
    if user is None or not _est_personnel_accueil(user):
        _compter(cle_echecs, ECHECS_ATS_FENETRE)
        return JsonResponse({"error": "Identifiants invalides"}, status=401)

    cache.delete(cle_echecs)
    jeton = signing.dumps({"uid": user.pk}, salt=JETON_ATS_SEL)
    return JsonResponse({"token": jeton, "username": user.username})


@csrf_exempt  # sans risque : authentification par en-tete, pas par cookie
@require_POST
@ats_required
def check_in(request, reference):
    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if not EventATS.objects.filter(event=reg.event, user=request.ats_user).exists():
        return JsonResponse(
            {"error": "Vous n'etes pas affecte a cet evenement"}, status=403
        )

    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Paiement requis"}, status=403)

    # Le pointeur est le compte ATS connecte (verifie par ats_required)
    pointeur = request.ats_user

    attendance, created = Attendance.objects.get_or_create(
        registration=reg, defaults={"checked_by": pointeur}
    )

    return JsonResponse(
        {
            "full_name": reg.full_name,
            "category": reg.category.get_name_display(),
            "payment_status": reg.payment_status,
            "already_checked_in": not created,
            "checked_at": attendance.checked_at.isoformat(),
        }
    )


@ats_required
def ats_events(request):
    """Evenements auxquels le compte ATS connecte est affecte."""
    items = EventATS.objects.filter(
        user=request.ats_user).select_related("event")
    data = [{"id": a.event_id, "title": a.event.title} for a in items]
    return JsonResponse(data, safe=False)


@ats_required
def ats_registrations(request, event_id):
    """Liste des inscrits d'un evenement, avec paiement et presence."""
    if not EventATS.objects.filter(event_id=event_id, user=request.ats_user).exists():
        return JsonResponse(
            {"error": "Vous n'etes pas affecte a cet evenement"}, status=403
        )

    regs = (
        places.inscriptions_actives(event_id)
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
    return JsonResponse({"stats": stats, "registrations": rows})


@require_GET
def org_registrations(request, event_id):
    """Consultation en lecture seule des inscrits (matrice des droits du CDC).

    - organisateur de l'evenement (groupes A2 ou N4) : ses propres evenements ;
    - N1, N2, N3 : lecture seule.
    """
    user = request.user
    if not user.is_authenticated or not user.is_active:
        return JsonResponse({"error": "Authentification requise"}, status=401)

    roles = set(user.groups.values_list("name", flat=True))
    if not roles & {"A2", "N4", "N1", "N2", "N3"}:
        return JsonResponse({"error": "Acces refuse"}, status=403)

    evenement = Event.objects.filter(pk=event_id).first()
    if evenement is None:
        return JsonResponse({"error": "Evenement introuvable"}, status=404)

    lecture_seule = bool(roles & {"N1", "N2", "N3"})
    if not lecture_seule and evenement.organizer_id != user.id:
        return JsonResponse(
            {"error": "Vous n'etes pas l'organisateur de cet evenement"}, status=403
        )

    regs = (
        places.inscriptions_actives(event_id)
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
    return JsonResponse(
        {"event": evenement.title, "stats": stats, "registrations": rows}
    )


def _cellule_csv(valeur):
    """Neutralise les formules (= + - @) pour qu'Excel ne les execute pas."""
    texte = str(valeur)
    if texte[:1] in ("=", "+", "-", "@", "\t", "\r"):
        texte = "'" + texte
    return texte


@ats_required
def ats_export_csv(request, event_id):
    """Export CSV de la liste des inscrits (IN-06)."""
    if not EventATS.objects.filter(event_id=event_id, user=request.ats_user).exists():
        return JsonResponse(
            {"error": "Vous n'etes pas affecte a cet evenement"}, status=403
        )

    regs = (
        places.inscriptions_actives(event_id)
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
    reponse.write("﻿")  # pour que les accents s'affichent bien dans Excel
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
    return reponse


def verify_certificate(request, code):
    try:
        doc = Document.objects.select_related("registration__event").get(
            verification_code=code,
            document_type=Document.DocumentType.CERTIFICATE,
        )
    except (Document.DoesNotExist, ValueError):
        return JsonResponse({"valid": False}, status=404)

    reg = doc.registration
    return JsonResponse(
        {
            "valid": not doc.is_revoked,
            "full_name": reg.full_name,
            "event": reg.event.title,
            "issued_at": doc.generated_at.isoformat(),
        }
    )


def attestation_ouverte(evenement):
    """L'attestation n'est delivree qu'apres la fin de l'evenement (IN-05).

    ATTESTATION_APRES_FIN=false la delivre tout de suite (demonstration).
    """
    if os.environ.get("ATTESTATION_APRES_FIN", "true").lower() == "false":
        return True
    if evenement.end_date is None:
        return False
    return timezone.now() >= evenement.end_date


def certificate(request, reference):
    from pathlib import Path

    try:
        reg = Registration.objects.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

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

    frontend = os.environ.get("FRONTEND_URL", "http://localhost:5173")
    url = f"{frontend}/verifier/{doc.verification_code}"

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


@csrf_exempt
@require_POST
@limiter("rejoindre", 30, 60)
def join_online(request, token):
    """Le participant en ligne ouvre son lien personnel : sa connexion vaut pointage (RG-16)."""
    info = (
        RegistrationInfo.objects.select_related("registration__event")
        .filter(personal_token=token)
        .first()
    )
    if info is None:
        return JsonResponse({"detail": "Lien invalide."}, status=404)

    reg = info.registration
    if info.mode != RegistrationInfo.Mode.ONLINE:
        return JsonResponse({"detail": "Cette inscription est en présentiel."}, status=400)
    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"detail": "Paiement non confirmé."}, status=402)

    User = get_user_model()
    systeme, cree = User.objects.get_or_create(
        username="pointage-en-ligne", defaults={"is_active": True}
    )
    if cree:
        systeme.set_unusable_password()
        systeme.save()

    presence, nouvelle = Attendance.objects.get_or_create(
        registration=reg, defaults={"checked_by": systeme}
    )
    return JsonResponse(
        {
            "full_name": reg.full_name,
            "event": str(reg.event),
            "already_joined": not nouvelle,
            "joined_at": presence.checked_at.isoformat(),
        }
    )
