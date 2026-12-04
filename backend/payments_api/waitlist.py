"""IN-05 : annulation d'inscription et liste d'attente (bonus)."""

import json

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from documents.models import Attendance, Document
from registrations.models import Registration, RegistrationCategory

from . import mailing, places
from .editions import _acces_edition
from .models import Cancellation, EventConfig, LodgingBooking, RegistrationInfo, WaitingEntry
from .views import limiter


def _position(entree):
    avant = WaitingEntry.objects.filter(
        event_id=entree.event_id, notified_at__isnull=True, converted_at__isnull=True
    ).filter(created_at__lt=entree.created_at)
    return avant.count() + 1


# ---------------------------------------------------------------
# Inscription sur la liste d'attente (public)
# ---------------------------------------------------------------
@csrf_exempt  # sans risque : route publique, sans cookie de session
@require_POST
@limiter("attente", 60, 600)
def rejoindre_liste(request, event_id):
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    full_name = str(body.get("full_name", "")).strip()
    email = str(body.get("email", "")).strip().lower()
    if not full_name:
        return JsonResponse({"error": "Nom obligatoire"}, status=400)
    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse({"error": "Email invalide"}, status=400)
    if body.get("consent") is not True:
        return JsonResponse(
            {"error": "Le consentement au traitement des donnees est obligatoire"},
            status=400,
        )
    try:
        categorie = RegistrationCategory.objects.get(
            id=body.get("category_id"), event_id=event_id, is_active=True
        )
    except (RegistrationCategory.DoesNotExist, ValueError, TypeError):
        return JsonResponse({"error": "Categorie invalide"}, status=400)

    with transaction.atomic():
        EventConfig.objects.select_for_update().filter(event_id=event_id).first()
        if places.places_libres(event_id) != 0:
            return JsonResponse(
                {"error": "Des places sont disponibles : inscrivez-vous directement"},
                status=409,
            )
        if Registration.objects.filter(event_id=event_id, email__iexact=email).exists():
            return JsonResponse({"error": "Cet email est deja inscrit"}, status=409)
        try:
            entree = WaitingEntry.objects.create(
                event_id=event_id,
                category=categorie,
                full_name=full_name,
                email=email,
                consent_at=timezone.now(),
            )
        except IntegrityError:
            return JsonResponse(
                {"error": "Cet email est deja sur la liste d'attente"}, status=409
            )
    return JsonResponse({"position": _position(entree)}, status=201)


# ---------------------------------------------------------------
# Lien recu par e-mail : informations de la place reservee (public)
# ---------------------------------------------------------------
@require_GET
@limiter("invitation", 60, 600)
def invitation(request, token):
    entree = (
        WaitingEntry.objects.select_related("event", "category")
        .filter(token=token)
        .first()
    )
    if entree is None:
        return JsonResponse({"valid": False}, status=404)
    valide = (
        entree.notified_at is not None
        and entree.converted_at is None
        and entree.expires_at is not None
        and entree.expires_at > timezone.now()
    )
    return JsonResponse(
        {
            "valid": valide,
            "full_name": entree.full_name,
            "email": entree.email,
            "event": entree.event.title,
            "event_id": entree.event_id,
            "category_id": entree.category_id,
            "category": entree.category.get_name_display(),
            "expires_at": entree.expires_at.isoformat() if entree.expires_at else None,
        }
    )


# ---------------------------------------------------------------
# Annulation (public, par la reference secrete de l'inscription)
# ---------------------------------------------------------------
@csrf_exempt  # sans risque : route publique, sans cookie de session
@require_POST
@limiter("annulation", 30, 600)
def annuler_inscription(request, reference):
    reg = (
        Registration.objects.select_related("event", "category")
        .filter(reference=reference)
        .first()
    )
    if reg is None:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)
    if hasattr(reg, "cancellation"):
        return JsonResponse({"error": "Inscription deja annulee"}, status=409)
    if Attendance.objects.filter(registration=reg).exists():
        return JsonResponse({"error": "Vous etes deja pointe present"}, status=409)
    debut = reg.event.start_date
    if debut and debut <= timezone.now():
        return JsonResponse(
            {"error": "L'evenement a commence : annulation impossible"}, status=409
        )

    paye = reg.payment_status == Registration.PaymentStatus.PAID
    with transaction.atomic():
        Cancellation.objects.create(
            registration=reg,
            was_paid=paye,
            refund_amount=reg.amount if paye else 0,
        )
        reg.payment_status = Registration.PaymentStatus.FAILED
        reg.save()
        Document.objects.filter(registration=reg).update(is_revoked=True)
        LodgingBooking.objects.filter(registration=reg).delete()

    mailing.annulation(reg, paye)
    places.promouvoir(reg.event_id)
    return JsonResponse(
        {
            "cancelled": True,
            "refund_due": paye,
            "refund_amount": str(reg.amount if paye else 0),
        }
    )


# ---------------------------------------------------------------
# Suivi pour l'organisateur
# ---------------------------------------------------------------
@require_GET
@limiter("editions", 60, 600)
def liste_attente_org(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur

    # utile si l'organisateur vient d'augmenter la capacite
    places.promouvoir(event_id)
    maintenant = timezone.now()
    entrees = []
    for e in WaitingEntry.objects.filter(event_id=event_id).select_related("category"):
        if e.converted_at:
            statut = "CONVERTED"
        elif e.notified_at and e.expires_at and e.expires_at <= maintenant:
            statut = "EXPIRED"
        elif e.notified_at:
            statut = "NOTIFIED"
        else:
            statut = "WAITING"
        entrees.append(
            {
                "name": e.full_name,
                "category": e.category.get_name_display(),
                "status": statut,
                "created_at": e.created_at.isoformat(),
            }
        )
    annulations = Cancellation.objects.filter(registration__event_id=event_id)
    return JsonResponse(
        {
            "capacity": places.capacite(event_id),
            "occupied": places.occupees(event_id),
            "reserved": places.reservees(event_id),
            "free": places.places_libres(event_id),
            "waiting": sum(1 for x in entrees if x["status"] == "WAITING"),
            "cancellations": annulations.count(),
            "refunds_due": str(
                sum((a.refund_amount for a in annulations if a.was_paid), 0)
            ),
            "entries": entrees,
        }
    )
