"""Bonus M4 : consulter et annuler son inscription (remboursement simule)."""
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from core.models import AuditLog, Notification
from core.notifications import notify_person
from documents.models import Attendance, Document
from registrations.models import Registration

from .models import Cancellation, LodgingBooking
from .online import join_url
from .views import limiter


def _trouver(reference, verrou=False):
    requete = Registration.objects.select_related("event", "category")
    if verrou:
        requete = requete.select_for_update(of=("self",))
    try:
        return requete.get(reference=reference)
    except (Registration.DoesNotExist, ValueError):
        return None


def raison_refus(reg):
    """Motif pour lequel l'annulation est impossible, ou None."""
    if hasattr(reg, "cancellation"):
        return "Cette inscription est déjà annulée"
    if Attendance.objects.filter(registration=reg).exists():
        return "Vous avez déjà été pointé : l'annulation est impossible"
    debut = reg.event.start_date
    if debut and debut <= timezone.now():
        return "L'événement a commencé : l'annulation est impossible"
    return None


@require_GET
@limiter("statut-inscription", 120, 600)
def status(request, reference):
    reg = _trouver(reference)
    if reg is None:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    annulation = getattr(reg, "cancellation", None)
    paye = reg.payment_status == Registration.PaymentStatus.PAID
    donnees = {
        "reference": str(reg.reference),
        "full_name": reg.full_name,
        "event": reg.event.title,
        "start_date": reg.event.start_date.isoformat() if reg.event.start_date else None,
        "category": reg.category.get_name_display(),
        "mode": reg.attendance_mode,
        "amount": str(reg.amount),
        "payment_status": reg.payment_status,
        "cancelled": annulation is not None,
        "cancelled_at": annulation.cancelled_at.isoformat() if annulation else None,
        "refund_amount": (
            str(annulation.refund_amount) if annulation and annulation.was_paid else None
        ),
        "can_cancel": raison_refus(reg) is None,
        "cancel_blocked_reason": raison_refus(reg),
        "present": Attendance.objects.filter(registration=reg).exists(),
    }
    if (
        paye
        and annulation is None
        and reg.attendance_mode == Registration.AttendanceMode.ONLINE
    ):
        donnees["join_url"] = join_url(reg)
    return JsonResponse(donnees)


@csrf_exempt  # la reference secrete de l'inscription fait autorite, comme pour le paiement
@require_POST
@limiter("annulation", 30, 600)
@transaction.atomic
def cancel(request, reference):
    reg = _trouver(reference, verrou=True)
    if reg is None:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)

    motif = raison_refus(reg)
    if motif:
        return JsonResponse({"error": motif}, status=409)

    paye = reg.payment_status == Registration.PaymentStatus.PAID
    annulation = Cancellation.objects.create(
        registration=reg,
        was_paid=paye,
        refund_amount=reg.amount if paye else 0,
    )

    # L'inscription n'est plus « payee » : badge, pointage, verification
    # et attestation la refusent donc automatiquement.
    reg.payment_status = Registration.PaymentStatus.FAILED
    reg.save(update_fields=["payment_status", "updated_at"])
    Document.objects.filter(registration=reg).update(is_revoked=True)
    LodgingBooking.objects.filter(registration=reg).delete()  # la place d'hebergement est liberee

    AuditLog.objects.create(
        actor=None,
        event=reg.event,
        action=AuditLog.Action.REVOKE,
        target_type="Registration",
        target_id=str(reg.pk),
        details={
            "reference": str(reg.reference),
            "was_paid": paye,
            "refund_amount": str(annulation.refund_amount),
        },
    )

    message = f"Votre inscription à « {reg.event.title} » est annulée."
    if paye:
        message += (
            f" Un remboursement de {annulation.refund_amount} DA vous sera versé "
            "par l'organisation."
        )
    notify_person(
        reg.email,
        event=reg.event,
        kind=Notification.NotificationType.REGISTRATION,
        title="Inscription annulée",
        message=message,
        name=reg.full_name,
    )

    # La place libérée est proposée à la personne suivante sur la liste d'attente.
    promues = 0
    if reg.attendance_mode == Registration.AttendanceMode.ONSITE:
        from .waitlist import promote

        promues = promote(reg.event)

    return JsonResponse(
        {
            "cancelled": True,
            "refund_amount": str(annulation.refund_amount) if paye else None,
            "promoted": promues,
        }
    )
