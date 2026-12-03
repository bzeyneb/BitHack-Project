
from io import BytesIO
from xml.sax.saxutils import escape

from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)


def generate_submission_receipt(submission):

    buffer = BytesIO()

    navy = colors.HexColor("#142D4E")
    blue = colors.HexColor("#2563EB")
    green = colors.HexColor("#15803D")
    light = colors.HexColor("#F1F5F9")

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=42,
        bottomMargin=42,
        title="Accusé de réception scientifique",
        author="BitHack - Plateforme universitaire"
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReceiptTitle",
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=28,
            textColor=navy,
            alignment=TA_CENTER,
            spaceAfter=12
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReceiptSubtitle",
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=blue,
            alignment=TA_CENTER
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReceiptBody",
            fontName="Helvetica",
            fontSize=10,
            leading=16,
            textColor=navy,
            splitLongWords=True
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReceiptSuccess",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=18,
            textColor=green,
            alignment=TA_CENTER
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReceiptFooter",
            fontName="Helvetica",
            fontSize=9,
            leading=14,
            textColor=colors.HexColor("#64748B"),
            alignment=TA_CENTER
        )
    )

    def paragraph(value, style="ReceiptBody"):

        return Paragraph(
            escape(str(value)),
            styles[style]
        )

    story = []

    # HEADER

    story.append(
        paragraph(
            "PLATEFORME UNIVERSITAIRE",
            "ReceiptSubtitle"
        )
    )

    story.append(
        paragraph(
            "Manifestations scientifiques - R6",
            "ReceiptSubtitle"
        )
    )

    story.append(Spacer(1, 24))

    story.append(
        paragraph(
            "Accusé de réception",
            "ReceiptTitle"
        )
    )

    story.append(
        paragraph(
            "Soumission scientifique",
            "ReceiptSubtitle"
        )
    )

    story.append(Spacer(1, 20))

    story.append(
        paragraph(
            "COMMUNICATION REÇUE AVEC SUCCÈS",
            "ReceiptSuccess"
        )
    )

    story.append(Spacer(1, 20))

    # SUBMISSION INFORMATION

    submitted_at = timezone.localtime(
        submission.submitted_at
    ).strftime("%d/%m/%Y à %H:%M %Z")

    author_name = (
        submission.submitted_by.get_full_name()
        or submission.submitted_by.username
    )

    information = [
        ("Référence", str(submission.reference)),
        ("Événement", submission.event.title),
        ("Institution", submission.event.institution.name),
        ("Titre", submission.title),
        ("Thème scientifique", submission.theme.name),
        ("Déposé par", author_name),
        ("Date de soumission", submitted_at),
        ("Version", str(submission.version)),
        ("Statut du dépôt", "Reçu")
    ]

    rows = [
        [
            paragraph(label),
            paragraph(value)
        ]
        for label, value in information
    ]

    table = Table(
        rows,
        colWidths=[140, document.width - 140],
        hAlign="LEFT"
    )

    table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (0, -1),
                light
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP"
            ),
            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.5,
                colors.HexColor("#CBD5E1")
            ),
            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.4,
                colors.HexColor("#E2E8F0")
            ),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10)
        ])
    )

    story.append(table)

    story.append(Spacer(1, 24))

    # IMPORTANT INFORMATION

    story.append(
        paragraph(
            "Informations importantes",
            "Heading2"
        )
    )

    story.append(
        paragraph(
            "Ce document confirme la réception de votre "
            "communication scientifique. Il ne constitue "
            "pas une décision d'acceptation."
        )
    )

    story.append(Spacer(1, 10))

    story.append(
        paragraph(
            "Votre communication est soumise à un processus "
            "d'évaluation scientifique en double aveugle. "
            "Vous pouvez suivre son avancement depuis "
            "votre espace auteur."
        )
    )

    story.append(Spacer(1, 10))

    story.append(
        paragraph(
            "Veuillez conserver votre référence de soumission "
            "pour toute correspondance concernant votre article."
        )
    )

    story.append(Spacer(1, 30))

    # FOOTER

    story.append(
        paragraph(
            "Document généré automatiquement par la plateforme R6.",
            "ReceiptFooter"
        )
    )

    story.append(
        paragraph(
            "BitHack 2.0 - Scientific Event Management System",
            "ReceiptFooter"
        )
    )

    document.build(story)

    buffer.seek(0)

    return buffer
