"""Bonus IN-06 : hebergement en residence universitaire, avec quotas."""
import csv
import json

from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from events.models import Event
from programs.services import check_program_permission
from registrations.models import Registration

from .models import Lodging, LodgingBooking
from .views import limiter


def _options(event_id):
    return [
        {"id": h.id, "name": h.name, "description": h.description,
         "places": h.places, "available": max(0, h.places - h.bookings.count())}
        for h in Lodging.objects.filter(event_id=event_id).prefetch_related("bookings")
    ]


def _reponse(reg):
    paye = reg.payment_status == Registration.PaymentStatus.PAID
    en_ligne = reg.attendance_mode == Registration.AttendanceMode.ONLINE
    resa = LodgingBooking.objects.filter(registration=reg).select_related("lodging").first()
    if hasattr(reg, "cancellation"):
        raison = "Inscription annulée."
    elif en_ligne:
        raison = "Réservé aux participants en présentiel."
    elif not paye:
        raison = "Disponible après confirmation du paiement."
    else:
        raison = ""
    return {
        "eligible": not raison,
        "reason": raison,
        "options": _options(reg.event_id),
        "booking": ({"lodging_id": resa.lodging_id, "name": resa.lodging.name}
                    if resa else None),
    }


@csrf_exempt  # la reference secrete de l'inscription fait autorite, comme pour le paiement
@limiter("hebergement", 120, 600)
def hebergement(request, reference):
    """GET : options et reservation ; POST {lodging_id} : reserver ou changer ; DELETE : liberer."""
    try:
        reg = Registration.objects.select_related("event").get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    if request.method == "GET":
        return JsonResponse(_reponse(reg))
    if request.method not in ("POST", "DELETE"):
        return JsonResponse({"error": "Methode non autorisee"}, status=405)

    if request.method == "DELETE":
        LodgingBooking.objects.filter(registration=reg).delete()
        return JsonResponse(_reponse(reg))

    donnees = _reponse(reg)
    if not donnees["eligible"]:
        return JsonResponse({"error": donnees["reason"]}, status=403)
    try:
        lodging_id = int(json.loads(request.body or b"{}").get("lodging_id"))
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError):
        return JsonResponse({"error": "Hebergement invalide"}, status=400)

    with transaction.atomic():
        h = Lodging.objects.select_for_update().filter(
            pk=lodging_id, event_id=reg.event_id).first()
        if h is None:
            return JsonResponse({"error": "Hebergement invalide"}, status=400)
        deja = LodgingBooking.objects.filter(registration=reg, lodging=h).exists()
        if not deja and h.bookings.count() >= h.places:
            return JsonResponse({"error": "Plus de place dans cet hebergement"}, status=409)
        LodgingBooking.objects.update_or_create(registration=reg, defaults={"lodging": h})
    return JsonResponse(_reponse(reg))


# ------------------------------------------------------- cote organisateur
def _event(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    check_program_permission(request.user, event)
    return event


def _ligne(h):
    n = h.bookings.count()
    return {"id": h.id, "name": h.name, "description": h.description,
            "places": h.places, "booked": n, "available": max(0, h.places - n)}


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def hebergements(request, event_id):
    """GET : hebergements et occupation ; POST {name, places, description} : en creer un."""
    event = _event(request, event_id)
    if request.method == "POST":
        name = str(request.data.get("name", "")).strip()
        try:
            places = int(request.data.get("places"))
        except (TypeError, ValueError):
            places = 0
        if not name or places < 1:
            raise ValidationError("Nom et nombre de places (au moins 1) obligatoires.")
        h = Lodging.objects.create(
            event=event, name=name[:150], places=places,
            description=str(request.data.get("description", ""))[:255])
        return Response(_ligne(h), status=201)
    return Response([_ligne(h) for h in Lodging.objects.filter(event=event)])


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def hebergement_supprimer(request, event_id, pk):
    event = _event(request, event_id)
    h = get_object_or_404(Lodging, pk=pk, event=event)
    if h.bookings.exists():
        return Response({"detail": "Des réservations existent : suppression impossible."},
                        status=409)
    h.delete()
    return Response(status=204)


def _cellule(valeur):
    texte = str(valeur)
    return "'" + texte if texte[:1] in ("=", "+", "-", "@") else texte


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def hebergements_csv(request, event_id):
    event = _event(request, event_id)
    r = HttpResponse(content_type="text/csv; charset=utf-8")
    r["Content-Disposition"] = f'attachment; filename="hebergements-evenement-{event_id}.csv"'
    r.write("﻿")
    w = csv.writer(r, delimiter=";")
    w.writerow(["Hébergement", "Nom", "Email", "Catégorie"])
    for b in LodgingBooking.objects.filter(lodging__event=event).select_related(
            "lodging", "registration__category").order_by(
            "lodging__name", "registration__full_name"):
        w.writerow([_cellule(b.lodging.name), _cellule(b.registration.full_name),
                    _cellule(b.registration.email),
                    _cellule(b.registration.category.get_name_display())])
    return r
