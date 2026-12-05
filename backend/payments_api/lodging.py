"""IN-06 : reservation d'hebergement en residence universitaire (bonus, places limitees)."""

import csv
import json

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from registrations.models import Registration

from .editions import _acces_edition
from .models import Lodging, LodgingBooking, RegistrationInfo
from .places import inscriptions_actives
from .views import _cellule_csv, limiter


def _options(event_id):
    options = []
    for h in Lodging.objects.filter(event_id=event_id).prefetch_related("bookings"):
        reservees = h.bookings.count()
        options.append(
            {
                "id": h.id,
                "name": h.name,
                "description": h.description,
                "places": h.places,
                "available": max(0, h.places - reservees),
            }
        )
    return options


def _reponse(reg):
    info = RegistrationInfo.objects.filter(registration=reg).first()
    en_ligne = info is not None and info.mode == RegistrationInfo.Mode.ONLINE
    paye = reg.payment_status == Registration.PaymentStatus.PAID
    reservation = LodgingBooking.objects.filter(
        registration=reg).select_related("lodging").first()
    if en_ligne:
        raison = "Réservé aux participants en présentiel."
    elif not paye:
        raison = "Disponible après confirmation du paiement."
    else:
        raison = ""
    return {
        "eligible": paye and not en_ligne,
        "reason": raison,
        "options": _options(reg.event_id),
        "booking": (
            {"lodging_id": reservation.lodging_id,
                "name": reservation.lodging.name}
            if reservation
            else None
        ),
    }


@csrf_exempt  # sans risque : route publique, sans cookie de session
@limiter("hebergement", 120, 600)
def hebergement(request, reference):
    """GET : options et reservation ; POST : reserver ou changer ; DELETE : annuler."""
    reg = Registration.objects.filter(reference=reference).first()
    if reg is None:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if request.method == "GET":
        return JsonResponse(_reponse(reg))

    if request.method not in ("POST", "DELETE"):
        return JsonResponse({"error": "Methode non autorisee"}, status=405)

    if hasattr(reg, "cancellation"):
        return JsonResponse({"error": "Inscription annulee"}, status=409)

    if request.method == "DELETE":
        LodgingBooking.objects.filter(registration=reg).delete()
        return JsonResponse(_reponse(reg))

    donnees = _reponse(reg)
    if not donnees["eligible"]:
        return JsonResponse({"error": donnees["reason"]}, status=403)
    try:
        body = json.loads(request.body or b"{}")
        lodging_id = int(body.get("lodging_id"))
    except (json.JSONDecodeError, TypeError, ValueError):
        return JsonResponse({"error": "Hebergement invalide"}, status=400)

    with transaction.atomic():
        h = (
            Lodging.objects.select_for_update()
            .filter(pk=lodging_id, event_id=reg.event_id)
            .first()
        )
        if h is None:
            return JsonResponse({"error": "Hebergement invalide"}, status=400)
        deja = LodgingBooking.objects.filter(
            registration=reg, lodging=h).exists()
        if not deja and h.bookings.count() >= h.places:
            return JsonResponse({"error": "Plus de place dans cet hebergement"}, status=409)
        LodgingBooking.objects.update_or_create(
            registration=reg, defaults={"lodging": h})
    return JsonResponse(_reponse(reg))


@require_GET
@limiter("editions", 60, 600)
def hebergements_csv(request, event_id):
    evenement, erreur = _acces_edition(request, event_id)
    if erreur:
        return erreur
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = (
        f'attachment; filename="hebergements-evenement-{event_id}.csv"'
    )
    reponse.write("﻿")
    ecrivain = csv.writer(reponse, delimiter=";")
    ecrivain.writerow(["Hébergement", "Nom", "Email", "Catégorie"])
    reservations = (
        LodgingBooking.objects.filter(
            lodging__event_id=event_id,
            registration__in=inscriptions_actives(event_id),
        )
        .select_related("lodging", "registration__category")
        .order_by("lodging__name", "registration__full_name")
    )
    for b in reservations:
        ecrivain.writerow(
            [
                _cellule_csv(b.lodging.name),
                _cellule_csv(b.registration.full_name),
                _cellule_csv(b.registration.email),
                _cellule_csv(b.registration.category.get_name_display()),
            ]
        )
    return reponse
