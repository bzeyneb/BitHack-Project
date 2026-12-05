"""Bonus : lettre d'invitation pour une demande de visa."""
import os

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from reportlab.platypus import Spacer, Table, TableStyle

from documents import pdfkit
from documents.pdfkit import P
from registrations.models import Registration


def visa_letter(request, reference):
    reg = Registration.objects.select_related(
        "event__institution", "event__organizer", "category"
    ).filter(reference=reference).first()
    if reg is None:
        return JsonResponse({"error": "Inscription introuvable"}, status=404)
    if reg.payment_status != Registration.PaymentStatus.PAID:
        return JsonResponse({"error": "Paiement requis"}, status=403)
    event = reg.event
    if event.end_date and event.end_date < timezone.now():
        return JsonResponse({"error": "La manifestation est terminée"}, status=403)

    frontend = os.environ.get("FRONTEND_URL", settings.FRONTEND_URL).rstrip("/")
    organizer = event.organizer.get_full_name() or event.organizer.username
    signature = Table(
        [[P("L'organisateur", "label")], [P(organizer, "value")],
         [P("Signature et cachet :", "small")], [""]],
        colWidths=[230], rowHeights=[None, None, None, 40], hAlign="RIGHT",
    )
    signature.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, pdfkit.LINE)]))
    story = [
        P(f"Le {pdfkit.when(timezone.now(), '%d/%m/%Y')}", "small"),
        Spacer(1, 12),
        P("À l'attention des services consulaires", "h2"),
        Spacer(1, 8),
        P("Madame, Monsieur,"),
        Spacer(1, 8),
        P(
            f"{reg.full_name} est inscrit(e) à la manifestation scientifique "
            f"« {event.title} », organisée par {event.institution.name}, et son "
            "inscription est réglée. Nous l'invitons à y participer.",
            "justified",
        ),
        Spacer(1, 10),
        pdfkit.card([
            ("Participant", reg.full_name),
            ("Qualité", reg.category.get_name_display()),
            ("Manifestation", event.title),
            ("Dates et lieu", pdfkit.period(event) or "À préciser"),
            ("Référence", str(reg.reference)),
        ]),
        Spacer(1, 10),
        P(
            "Cette lettre est établie pour appuyer une demande de visa. Elle ne "
            "garantit pas sa délivrance et n'engage aucune prise en charge des "
            "frais de voyage ou de séjour. Elle n'est valable que signée et "
            "revêtue du cachet de l'organisateur.",
            "justified",
        ),
        Spacer(1, 10),
        signature,
        Spacer(1, 10),
        pdfkit.QrBlock(
            f"{frontend}/verifier-inscription/{reg.reference}",
            "Vérifier cette inscription",
            "Le code renvoie vers la page publique de vérification.",
            size=62,
        ),
    ]
    content = pdfkit.build_document(
        story, title="Lettre d'invitation", kicker="Demande de visa",
        subtitle=event.title,
    )
    response = HttpResponse(content, content_type="application/pdf")
    response["Cache-Control"] = "private, no-store"
    return response
