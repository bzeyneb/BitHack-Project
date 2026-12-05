"""Participation en ligne : lien personnel signe, la connexion vaut pointage."""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt

from core.models import AuditLog
from documents.models import Attendance
from registrations.models import Registration

SALT = "online.join.v1"


def join_url(registration):
    token = signing.dumps(str(registration.reference), salt=SALT)
    return f"{settings.FRONTEND_URL.rstrip('/')}/api/payments/join/{token}/"


def system_user():
    user, created = get_user_model().objects.get_or_create(
        username="connexion.en.ligne"
    )
    if created:
        user.set_unusable_password()
        user.save()
    return user


def page(body, status=200):
    response = HttpResponse(
        "<!doctype html><html lang='fr'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Participation en ligne</title>"
        "<body style='font-family:system-ui;max-width:520px;margin:40px auto;padding:0 16px'>"
        f"{body}</body></html>",
        status=status,
    )
    response["Cache-Control"] = "private, no-store"
    response["Referrer-Policy"] = "no-referrer"
    return response


@csrf_exempt  # le jeton signe du lien fait autorite, aucune session utilisee
def join(request, token):
    try:
        reference = signing.loads(token, salt=SALT)
        registration = Registration.objects.select_related("event").get(
            reference=reference
        )
    except (signing.BadSignature, Registration.DoesNotExist):
        return page("<h1>Lien invalide</h1>", 404)

    event = registration.event
    title = f"<h1>{escape(event.title)}</h1><p>{escape(registration.full_name)}</p>"
    if (
        registration.payment_status != Registration.PaymentStatus.PAID
        or registration.attendance_mode != Registration.AttendanceMode.ONLINE
    ):
        return page(title + "<p>Inscription en ligne non réglée.</p>", 403)
    now = timezone.now()
    if not (
        event.start_date and event.end_date
        and event.start_date - timedelta(minutes=30) <= now <= event.end_date
    ):
        return page(
            title + "<p>La connexion n'est possible que pendant la manifestation.</p>",
            403,
        )
    if request.method != "POST":
        return page(
            title + "<form method='post'><button style='padding:14px 22px'>"
            "Rejoindre la manifestation</button></form>"
        )
    attendance, created = Attendance.objects.get_or_create(
        registration=registration, defaults={"checked_by": system_user()}
    )
    if created:
        AuditLog.objects.create(
            event=event,
            action=AuditLog.Action.CHECK_IN,
            target_type="Attendance",
            target_id=str(attendance.pk),
            details={"operation": "ONLINE_JOIN"},
        )
    links = "".join(
        f"<li><a href='{escape(s.meeting_url)}' rel='noreferrer'>{escape(s.title)}</a></li>"
        for s in event.scientific_sessions.exclude(meeting_url="")
    )
    return page(
        title + "<p><strong>Présence enregistrée.</strong></p>"
        + (f"<ul>{links}</ul>" if links else "<p>Aucun lien de session pour le moment.</p>")
    )
