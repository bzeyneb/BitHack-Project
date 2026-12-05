"""Editions PDF : programme (D-01), livre des resumes (D-02), listes (D-04)."""
import io
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated

from documents.models import Attendance
from events.models import Event
from registrations.models import Registration
from submissions.models import Submission

from .models import ProgramSettings
from .services import check_program_permission

STYLES = getSampleStyleSheet()


def text(value, style="BodyText"):
    return Paragraph(escape(str(value)), STYLES[style])


def when(value):
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M")


def pdf_response(filename, story):
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=filename).build(story)
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{filename}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


def grid(rows, widths):
    table = Table(
        [[text(cell) for cell in row] for row in rows],
        colWidths=widths, repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return table


def published_event(request, slug):
    """Public si le programme est publie ; l'organisateur peut toujours."""
    event = get_object_or_404(Event, slug=slug)
    if ProgramSettings.objects.filter(event=event, is_published=True).exists():
        return event
    if request.user.is_authenticated and request.user.id == event.organizer_id:
        return event
    raise NotFound("Programme non publié.")


def sessions_of(event):
    return event.scientific_sessions.order_by("start_at", "id")


def talks(session):
    """Communications maintenues : acceptees et non retirees."""
    return session.communications.filter(
        submission__is_withdrawn=False,
        submission__decision=Submission.Decision.ACCEPTED,
    ).select_related("submission", "presenter").order_by("position", "id")


def header(event, title):
    return [
        text(title, "Title"),
        text(event.title, "Heading2"),
        text(f"Du {when(event.start_date)} au {when(event.end_date)} - {event.location}"),
        Spacer(1, 12),
    ]


@api_view(["GET"])
@permission_classes([AllowAny])
def program_pdf(request, slug):
    event = published_event(request, slug)
    story = header(event, "Programme scientifique")
    for session in sessions_of(event):
        story += [
            text(session.title, "Heading2"),
            text(
                f"{when(session.start_at)} - {when(session.end_at)} | "
                f"{session.room or 'En ligne'} | {session.get_mode_display()}"
            ),
        ]
        if session.chair_name:
            story.append(text(f"Président de séance : {session.chair_name}"))
        for item in talks(session):
            story.append(text(
                f"{item.position}. {item.submission.title} - "
                f"{item.presenter.full_name} ({item.duration_minutes} min)"
            ))
        for guest in session.guests.all():
            story.append(text(
                f"Invité : {guest.full_name} ({guest.affiliation}) - {guest.talk_title}"
            ))
        story.append(Spacer(1, 10))
    return pdf_response("programme", story)


@api_view(["GET"])
@permission_classes([AllowAny])
def abstracts_pdf(request, slug):
    event = published_event(request, slug)
    chapters = [(s, list(talks(s))) for s in sessions_of(event)]
    chapters = [(s, items) for s, items in chapters if items]
    story = header(event, "Livre des résumés") + [text("Sommaire", "Heading1")]
    for session, items in chapters:
        story.append(text(session.title, "Heading3"))
        story += [text(f"- {item.submission.title}") for item in items]
    for session, items in chapters:
        story += [PageBreak(), text(session.title, "Heading1")]
        for item in items:
            authors = "; ".join(
                f"{a.full_name} ({a.institution.name})"
                for a in item.submission.authors.select_related("institution")
            )
            story += [
                text(item.submission.title, "Heading2"),
                text(authors, "Italic"),
                Spacer(1, 6),
                text(item.submission.abstract),
                text(f"Mots-clés : {item.submission.keywords}"),
                Spacer(1, 14),
            ]
    return pdf_response("livre-des-resumes", story)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def participants_pdf(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    check_program_permission(request.user, event)
    present = set(Attendance.objects.filter(
        registration__event=event
    ).values_list("registration_id", flat=True))
    rows = [["Nom", "Catégorie", "Paiement", "Présent"]]
    for item in Registration.objects.filter(event=event).select_related(
        "category"
    ).order_by("category__name", "full_name"):
        category = "Invité" if item.category.name == "GUEST" else item.category.get_name_display()
        rows.append([
            item.full_name, category, item.get_payment_status_display(),
            "Oui" if item.pk in present else "Non",
        ])
    return pdf_response(
        "participants",
        header(event, "Liste des participants") + [grid(rows, [190, 110, 90, 60])],
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def attendance_sheets_pdf(request, event_id):
    """Une feuille d'emargement par session : inscrits ayant paye."""
    event = get_object_or_404(Event, pk=event_id)
    check_program_permission(request.user, event)
    people = list(Registration.objects.filter(
        event=event, payment_status=Registration.PaymentStatus.PAID
    ).order_by("full_name").values_list("full_name", flat=True))
    story = []
    for session in sessions_of(event):
        if story:
            story.append(PageBreak())
        story += header(event, "Feuille d'émargement") + [
            text(f"{session.title} - {when(session.start_at)}", "Heading3"),
            grid([["Nom", "Signature"]] + [[n, ""] for n in people], [220, 230]),
        ]
    if not story:
        raise NotFound("Aucune session au programme.")
    return pdf_response("emargement", story)
