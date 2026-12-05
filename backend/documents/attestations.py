"""Delivrance des attestations (RG-11, D-03)."""
import io
import os

import qrcode
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.models import AuditLog
from events.models import CommitteeMember, Event
from programs.models import SessionCommunication
from registrations.models import Registration
from submissions.models import ReviewAssignment, Submission

from .models import Attestation, Document


@transaction.atomic
def issue_attestations(event, actor):
    now = timezone.now()
    if not event.end_date or event.end_date > now:
        raise ValidationError(
            "Les attestations sont délivrées après la fin de l'événement."
        )
    created = {
        "participation": 0, "communication": 0, "evaluator": 0,
        "organisation": 0, "volunteer": 0,
    }

    # Comite d'organisation et benevoles : membres declares.
    for member in event.organisation_members.select_related("user"):
        if not member.user.email:
            continue
        volunteer = member.role == "VOLUNTEER"
        _, new = Attestation.objects.get_or_create(
            event=event,
            kind=(Attestation.Kind.VOLUNTEER if volunteer
                  else Attestation.Kind.ORGANISATION),
            email=member.user.email.lower(),
            submission=None,
            defaults={
                "full_name": member.user.get_full_name() or member.user.username
            },
        )
        created["volunteer" if volunteer else "organisation"] += new

    # Participation : inscription payee ET presence pointee.
    for registration in Registration.objects.filter(
        event=event,
        payment_status=Registration.PaymentStatus.PAID,
        attendance__isnull=False,
    ):
        _, new = Document.objects.get_or_create(
            registration=registration,
            document_type=Document.DocumentType.CERTIFICATE,
        )
        created["participation"] += new

    # Communication : presentateur dont la session a eu lieu.
    for placement in SessionCommunication.objects.filter(
        session__event=event,
        session__end_at__lte=now,
        submission__decision=Submission.Decision.ACCEPTED,
        submission__is_withdrawn=False,
    ).select_related("presenter", "submission"):
        _, new = Attestation.objects.get_or_create(
            event=event,
            kind=Attestation.Kind.COMMUNICATION,
            email=placement.presenter.email.lower(),
            submission=placement.submission,
            defaults={"full_name": placement.presenter.full_name},
        )
        created["communication"] += new

    # Evaluateur : toutes les evaluations assignees sont rendues.
    for member in CommitteeMember.objects.filter(
        event=event, role=CommitteeMember.Role.REVIEWER
    ).select_related("user"):
        assigned = member.review_assignments.exclude(
            status=ReviewAssignment.Status.CONFLICT
        )
        if not assigned.exists() or assigned.exclude(
            status=ReviewAssignment.Status.COMPLETED
        ).exists():
            continue
        _, new = Attestation.objects.get_or_create(
            event=event,
            kind=Attestation.Kind.EVALUATOR,
            email=member.user.email.lower(),
            submission=None,
            defaults={
                "full_name": member.user.get_full_name() or member.user.username
            },
        )
        created["evaluator"] += new

    AuditLog.objects.create(
        actor=actor,
        event=event,
        action=AuditLog.Action.GENERATE,
        target_type="Attestation",
        target_id=str(event.pk),
        details=created,
    )
    return created


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def issue(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    if event.organizer_id != request.user.id:
        raise PermissionDenied("Réservé à l'organisateur de l'événement.")
    return Response({"created": issue_attestations(event, request.user)})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def mine(request):
    user = request.user
    # Sans adresse e-mail, seules les inscriptions liees au compte comptent.
    own = Q(registration__user=user)
    items = []
    if user.email:
        own |= Q(registration__email__iexact=user.email)
        for item in Attestation.objects.filter(
            email__iexact=user.email, is_revoked=False
        ).select_related("event"):
            items.append({
                "kind": item.get_kind_display(),
                "event": item.event.title,
                "code": str(item.verification_code),
                "pdf": f"attestations/{item.verification_code}/pdf/",
            })
    for document in Document.objects.filter(
        own,
        document_type=Document.DocumentType.CERTIFICATE,
        is_revoked=False,
    ).select_related("registration__event"):
        items.append({
            "kind": "Participation",
            "event": document.registration.event.title,
            "code": str(document.verification_code),
            "pdf": (
                f"payments/registrations/"
                f"{document.registration.reference}/certificate/"
            ),
        })
    response = Response({"results": items})
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
@permission_classes([AllowAny])
def pdf(request, code):
    item = get_object_or_404(
        Attestation.objects.select_related("event", "submission"),
        verification_code=code,
        is_revoked=False,
    )
    frontend = os.environ.get("FRONTEND_URL", settings.FRONTEND_URL).rstrip("/")
    qr = io.BytesIO()
    qrcode.make(
        f"{frontend}/verification/{item.verification_code}", border=1
    ).save(qr, format="PNG")
    qr.seek(0)

    width, height = landscape(A4)
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=(width, height))
    page.setFont("Helvetica-Bold", 28)
    page.drawCentredString(
        width / 2, height - 120,
        f"ATTESTATION - {item.get_kind_display().upper()}",
    )
    page.setFont("Helvetica", 14)
    page.drawCentredString(width / 2, height - 180, "Il est certifié que")
    page.setFont("Helvetica-Bold", 26)
    page.drawCentredString(width / 2, height - 225, item.full_name[:45])
    page.setFont("Helvetica", 14)
    if item.submission:
        page.drawCentredString(
            width / 2, height - 270, "a présenté la communication"
        )
        page.drawCentredString(
            width / 2, height - 295, item.submission.title[:80]
        )
    else:
        sentence = {
            Attestation.Kind.EVALUATOR:
                "a rendu l'ensemble de ses évaluations scientifiques",
            Attestation.Kind.ORGANISATION:
                "a été membre du comité d'organisation",
            Attestation.Kind.VOLUNTEER: "a participé en tant que bénévole",
        }.get(item.kind, "")
        page.drawCentredString(width / 2, height - 270, sentence)
    page.setFont("Helvetica-Bold", 16)
    page.drawCentredString(width / 2, height - 345, item.event.title[:70])
    page.drawImage(ImageReader(qr), width - 170, 50, width=110, height=110)
    page.setFont("Helvetica", 9)
    page.drawString(60, 60, f"Code : {item.verification_code}")
    page.save()

    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Cache-Control"] = "private, no-store"
    return response
