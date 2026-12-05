"""Editions PDF : programme (D-01), livre des resumes (D-02), listes (D-04)."""
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from reportlab.platypus import CondPageBreak, PageBreak, Spacer
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated

from documents import pdfkit
from documents.models import Attendance
from documents.pdfkit import P, when
from events.models import Event
from registrations.models import Registration
from submissions.models import Submission

from .models import ProgramSettings
from .services import check_program_permission


def pdf_response(filename, story, **page):
    response = HttpResponse(
        pdfkit.build_document(story, **page), content_type="application/pdf"
    )
    response["Content-Disposition"] = f'inline; filename="{filename}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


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


def page_of(event, title, kicker):
    return {
        "title": title, "kicker": kicker, "running": event.title,
        "subtitle": f"{event.title} — {pdfkit.period(event)}",
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def program_pdf(request, slug):
    event = published_event(request, slug)
    story = []
    for session in sessions_of(event):
        meta = (
            f"{when(session.start_at)} - {when(session.end_at, '%H:%M')}   |   "
            f"{session.room or 'En ligne'}   |   {session.get_mode_display()}"
        )
        if session.chair_name:
            meta += f"   |   Président de séance : {session.chair_name}"
        rows = [
            [str(item.position), P(item.submission.title, "value"),
             item.presenter.full_name, f"{item.duration_minutes} min"]
            for item in talks(session)
        ]
        rows += [
            [pdfkit.Pill("Invité", pdfkit.ORANGE), P(guest.talk_title, "value"),
             f"{guest.full_name} ({guest.affiliation})", ""]
            for guest in session.guests.all()
        ]
        story += [CondPageBreak(120), pdfkit.banner(session.title, meta)]
        if rows:
            story.append(pdfkit.table(
                ["N°", "Communication", "Intervenant", "Durée"],
                rows, [62, 245, 146, 58],
            ))
        story.append(Spacer(1, 18))
    if not story:
        story = [P("Aucune session n'est encore programmée.")]
    return pdf_response(
        "programme", story,
        **page_of(event, "Programme scientifique", "Programme officiel"),
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def abstracts_pdf(request, slug):
    event = published_event(request, slug)
    chapters = [(s, list(talks(s))) for s in sessions_of(event)]
    chapters = [(s, items) for s, items in chapters if items]
    story = [PageBreak(), P("Sommaire", "h1"), Spacer(1, 8)]
    for session, items in chapters:
        story += [
            CondPageBreak(90),
            pdfkit.banner(session.title, when(session.start_at)),
            pdfkit.table(
                ["Communication", "Présenté par"],
                [[item.submission.title, item.presenter.full_name] for item in items],
                [350, 161],
            ),
            Spacer(1, 14),
        ]
    for session, items in chapters:
        story += [PageBreak(), pdfkit.banner(session.title, when(session.start_at)),
                  Spacer(1, 16)]
        for item in items:
            authors = "; ".join(
                f"{a.full_name} ({a.institution.name})"
                for a in item.submission.authors.select_related("institution")
            )
            story += [
                CondPageBreak(120),
                P(item.submission.title, "h2"),
                P(authors, "authors"),
                Spacer(1, 7),
                P(item.submission.abstract, "justified"),
                Spacer(1, 8),
                pdfkit.card([("Mots-clés", item.submission.keywords)]),
                Spacer(1, 22),
            ]
    return pdf_response(
        "livre-des-resumes", story, title="Livre des résumés",
        kicker="Actes de la manifestation", running=event.title,
        cover_event=event,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def participants_pdf(request, event_id):
    event = get_object_or_404(Event, pk=event_id)
    check_program_permission(request.user, event)
    present = set(Attendance.objects.filter(
        registration__event=event
    ).values_list("registration_id", flat=True))
    rows, paid = [], 0
    people = Registration.objects.filter(event=event).select_related(
        "category"
    ).order_by("category__name", "full_name")
    for number, item in enumerate(people, 1):
        category = "Invité" if item.category.name == "GUEST" else item.category.get_name_display()
        paid += item.payment_status == Registration.PaymentStatus.PAID
        rows.append([
            str(number), P(item.full_name, "value"), category,
            item.get_payment_status_display(),
            pdfkit.Pill("Oui") if item.pk in present else "Non",
        ])
    story = [
        pdfkit.stats([
            (len(rows), "Inscrits"), (paid, "Paiements confirmés"),
            (len(present), "Présents"),
        ]),
        Spacer(1, 18),
        pdfkit.table(
            ["N°", "Nom", "Catégorie", "Paiement", "Présent"],
            rows, [34, 186, 117, 100, 74],
        ),
    ]
    return pdf_response(
        "participants", story,
        **page_of(event, "Liste des participants", "Document interne"),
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
        meta = f"{when(session.start_at)}   |   {session.room or 'En ligne'}"
        story += [
            pdfkit.banner(session.title, meta),
            Spacer(1, 10),
            pdfkit.table(
                ["N°", "Nom", "Signature"],
                [[str(i), P(name, "value"), ""] for i, name in enumerate(people, 1)],
                [34, 217, 260], row_padding=11,
            ),
        ]
    if not story:
        raise NotFound("Aucune session au programme.")
    return pdf_response(
        "emargement", story,
        **page_of(event, "Feuille d'émargement", "Pointage des présences"),
    )
