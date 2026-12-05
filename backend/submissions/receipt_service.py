"""Accuse de reception d'une communication."""
from io import BytesIO

from django.utils import timezone
from reportlab.platypus import Spacer

from documents import pdfkit
from documents.pdfkit import P


def generate_submission_receipt(submission):
    submitted_at = timezone.localtime(
        submission.submitted_at
    ).strftime("%d/%m/%Y à %H:%M %Z")
    author = (
        submission.submitted_by.get_full_name()
        or submission.submitted_by.username
    )
    story = [
        pdfkit.Pill("COMMUNICATION REÇUE AVEC SUCCÈS"),
        Spacer(1, 16),
        P(submission.title, "h1"),
        Spacer(1, 8),
        pdfkit.card([
            ("Référence", str(submission.reference)),
            ("Événement", submission.event.title),
            ("Institution", submission.event.institution.name),
            ("Thème scientifique", submission.theme.name),
            ("Déposé par", author),
            ("Date de soumission", submitted_at),
            ("Version", str(submission.version)),
            ("Statut du dépôt", "Reçu"),
        ]),
        Spacer(1, 22),
        P("Informations importantes", "h2"),
        P(
            "Ce document confirme la réception de votre communication "
            "scientifique. Il ne constitue pas une décision d'acceptation.",
            "justified",
        ),
        Spacer(1, 8),
        P(
            "Votre communication est évaluée en double aveugle. Suivez son "
            "avancement depuis votre espace auteur et conservez votre "
            "référence pour toute correspondance.",
            "justified",
        ),
        Spacer(1, 28),
        P("Document généré automatiquement par la plateforme.", "note"),
    ]
    return BytesIO(pdfkit.build_document(
        story, title="Accusé de réception", kicker="Soumission scientifique",
        subtitle=submission.event.title,
    ))
